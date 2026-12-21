import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ONTOLOGY = os.path.join(HERE, "ontology.py")

ORDERS_SQL = """CREATE TABLE orders (
  id integer PRIMARY KEY,
  total numeric(10,2),
  cost numeric(10,2),
  PRIMARY KEY (id)
);
"""
SALESFORCE_FIELD = """<?xml version="1.0" encoding="UTF-8"?>
<CustomField xmlns="http://soap.sforce.com/2006/04/metadata">
  <fullName>Gross_Profit__c</fullName>
  <label>Gross Profit</label>
  <type>Currency</type>
</CustomField>
"""


class OntologyCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        subprocess.run(["git", "init"], cwd=self.repo, capture_output=True, check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, relative, content):
        path = os.path.join(self.repo, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as target:
            target.write(content)

    def run_tool(self, *args):
        return subprocess.run([sys.executable, ONTOLOGY, *args], cwd=self.repo,
                              capture_output=True, text=True)

    def data(self):
        with open(os.path.join(self.repo, ".ddd", "ontology.json")) as data_file:
            return json.load(data_file)

    def add_gross_profit(self, when="on a quote line", field="orders.total", *extra):
        return self.run_tool("add", "gross profit", "--means", "price minus cost", "--when", when,
                             "--field", field, *extra)


class TestDraft(OntologyCase):
    def test_finds_sql_columns_and_skips_constraints(self):
        self.write("db/schema.sql", ORDERS_SQL)
        result = self.run_tool("draft")
        self.assertEqual(result.returncode, 0, result.stdout)
        fields = [entry["field"] for entry in self.data()["catalog"]]
        self.assertEqual(fields, ["orders.cost", "orders.id", "orders.total"])

    def test_finds_salesforce_field_with_label(self):
        self.write("force-app/objects/Quote__c/fields/Gross_Profit__c.field-meta.xml", SALESFORCE_FIELD)
        self.run_tool("draft")
        entry = self.data()["catalog"][0]
        self.assertEqual((entry["field"], entry["label"]), ("Quote__c.Gross_Profit__c", "Gross Profit"))

    def test_finds_prisma_and_python_models(self):
        self.write("schema.prisma", "model Deal {\n  id Int @id\n  margin Float\n}\n")
        self.write("app/models.py", "class Invoice(models.Model):\n    amount = models.DecimalField()\n")
        self.run_tool("draft")
        fields = [entry["field"] for entry in self.data()["catalog"]]
        self.assertIn("Deal.margin", fields)
        self.assertIn("Invoice.amount", fields)

    def test_draft_keeps_terms_and_reports_a_field_that_went_away(self):
        self.write("db/schema.sql", ORDERS_SQL)
        self.run_tool("draft")
        self.add_gross_profit()
        self.write("db/schema.sql", "CREATE TABLE orders (id integer, cost numeric);\n")
        result = self.run_tool("draft")
        self.assertIn("stale: gross profit / on a quote line names orders.total", result.stdout)
        kept = [entry for entry in self.data()["terms"] if entry["origin"] == "user"]
        self.assertEqual(len(kept), 1)


class TestAutoOntology(OntologyCase):
    def test_draft_guesses_terms_for_money_words_and_repeated_columns_but_not_ids(self):
        self.write("db/schema.sql", "CREATE TABLE orders (id int, total numeric, note text);\n"
                                    "CREATE TABLE invoices (id int, total numeric);\n")
        self.run_tool("draft")
        guessed = {(entry["term"], entry["when"]) for entry in self.data()["terms"]}
        self.assertEqual(guessed, {("total", "on every object that has it")})

    def test_one_column_on_two_objects_is_one_shared_term_and_one_question(self):
        self.write("force-app/objects/Product_Item__c/fields/Price_Book_Year__c.field-meta.xml",
                   SALESFORCE_FIELD.replace("Gross_Profit__c", "Price_Book_Year__c").replace("Gross Profit", "Price Book Year"))
        self.write("force-app/objects/Quote_Line_Item__c/fields/Price_Book_Year__c.field-meta.xml",
                   SALESFORCE_FIELD.replace("Gross_Profit__c", "Price_Book_Year__c").replace("Gross Profit", "Price Book Year"))
        self.run_tool("draft")
        terms = self.data()["terms"]
        self.assertEqual(len(terms), 1)
        self.assertEqual((terms[0]["applies"], len(terms[0]["fields"])), ("all", 2))
        questions = self.run_tool("questions").stdout
        self.assertIn("[same-everywhere] 'Price Book Year' appears on", questions)
        self.assertEqual(questions.count("[same-everywhere]"), 1)
        self.run_tool("confirm", "Price Book Year", "--when", "on every object that has it")
        self.assertIn("nothing left to ask", self.run_tool("questions").stdout)

    def test_lookup_of_a_shared_term_applies_to_all_and_never_says_pick_one(self):
        self.run_tool("add", "price book year", "--means", "the year", "--when", "on any object", "--all",
                      "--field", "Product_Item__c.Year", "--field", "Quote_Line_Item__c.Year", "--confirmed")
        output = self.run_tool("lookup", "set the price book year").stdout
        self.assertIn("applies to all of: product_item__c.year, quote_line_item__c.year", output.lower())
        self.assertNotIn("several situations", output)
        self.assertNotIn("drafted", output)

    def test_split_turns_a_shared_term_into_one_entry_per_object(self):
        self.run_tool("add", "price book year", "--means", "the year", "--when", "on any object", "--all",
                      "--field", "Product.Year", "--field", "QuoteLine.Year")
        self.run_tool("split", "price book year")
        terms = self.data()["terms"]
        self.assertEqual(sorted(entry["when"] for entry in terms), ["on Product", "on QuoteLine"])
        self.assertEqual({entry["applies"] for entry in terms}, {"one"})

    def test_redraft_regroups_untouched_guesses_but_keeps_confirmed_terms(self):
        self.write("db/schema.sql", "CREATE TABLE orders (total numeric);\nCREATE TABLE invoices (total numeric);\n")
        self.run_tool("draft")
        self.run_tool("confirm", "total", "--when", "on every object that has it")
        self.run_tool("draft")
        terms = self.data()["terms"]
        self.assertEqual((len(terms), terms[0]["status"]), (1, "confirmed"))

    def test_ignored_guess_is_not_guessed_again(self):
        self.write("db/schema.sql", "CREATE TABLE orders (cost numeric);\n")
        self.run_tool("draft")
        self.run_tool("ignore", "cost", "--when", "on orders")
        self.run_tool("draft")
        self.assertEqual(self.data()["terms"], [])

    def test_renamed_field_is_spotted_and_retarget_moves_terms_and_logs_why(self):
        self.write("db/schema.sql", "CREATE TABLE orders (total numeric);\n")
        self.run_tool("draft")
        self.add_gross_profit("on a quote line", "orders.total")
        self.write("db/schema.sql", "CREATE TABLE orders (total_amount numeric);\n")
        result = self.run_tool("draft")
        self.assertIn("renamed to orders.total_amount?", result.stdout)
        self.run_tool("retarget", "orders.total", "orders.total_amount", "--because", "column renamed")
        entry = [item for item in self.data()["terms"] if item["term"] == "gross profit"][0]
        self.assertEqual(entry["fields"], ["orders.total_amount"])
        self.assertEqual(entry["history"][0]["because"], "column renamed")
        self.assertEqual(self.run_tool("check").returncode, 0)


class TestReport(OntologyCase):
    def test_report_lists_what_changed_today_and_what_is_stale(self):
        self.add_gross_profit("on a quote line", "orders.total")
        output = self.run_tool("report").stdout
        self.assertIn("changed today: gross profit / on a quote line", output)
        self.assertIn("0 stale, 1 changed today, 1 still drafted", output)


class TestAdd(OntologyCase):
    def test_refuses_a_field_missing_from_the_catalog_and_names_the_closest(self):
        self.write("db/schema.sql", ORDERS_SQL)
        self.run_tool("draft")
        result = self.add_gross_profit(field="orders.totl")
        self.assertEqual(result.returncode, 1)
        self.assertIn("closest: orders.total", result.stdout)

    def test_accepts_any_field_when_no_catalog_exists(self):
        self.assertEqual(self.add_gross_profit(field="Anything.Goes").returncode, 0)

    def test_same_term_in_two_situations_is_two_entries(self):
        self.add_gross_profit("on a quote line", "a.b")
        self.add_gross_profit("on the opportunity", "c.d")
        self.assertEqual(len(self.data()["terms"]), 2)

    def test_adding_the_same_term_and_situation_again_replaces_it(self):
        self.add_gross_profit("on a quote line", "a.b")
        self.add_gross_profit("on a quote line", "c.d")
        terms = self.data()["terms"]
        self.assertEqual((len(terms), terms[0]["fields"]), (1, ["c.d"]))

    def test_new_term_is_drafted_until_confirmed(self):
        self.add_gross_profit()
        self.assertEqual(self.data()["terms"][0]["status"], "drafted")
        self.run_tool("confirm", "gross profit", "--when", "on a quote line")
        self.assertEqual(self.data()["terms"][0]["status"], "confirmed")

    def test_readable_page_is_rewritten(self):
        self.add_gross_profit("on a quote line", "a.b", "--not", "a.margin")
        with open(os.path.join(self.repo, ".ddd", "ontology.md")) as page:
            text = page.read()
        self.assertIn("## gross profit — on a quote line (drafted)", text)
        self.assertIn("Not: a.margin", text)


class TestLookup(OntologyCase):
    def test_finds_a_term_inside_a_sentence(self):
        self.add_gross_profit("on a quote line", "a.b")
        result = self.run_tool("lookup", "update the gross profit on this")
        self.assertEqual(result.returncode, 0)
        self.assertIn("fields (first wins): a.b", result.stdout)
        self.assertIn("drafted, not confirmed", result.stdout)

    def test_finds_by_alias(self):
        self.add_gross_profit("on a quote line", "a.b", "--alias", "GP")
        self.assertEqual(self.run_tool("lookup", "fix the GP").returncode, 0)

    def test_several_different_situations_say_to_use_the_one_the_request_names(self):
        self.add_gross_profit("on a quote line", "a.b")
        self.add_gross_profit("on the opportunity", "c.d")
        self.assertIn("use the one the request names", self.run_tool("lookup", "gross profit").stdout)

    def test_unknown_phrase_exits_one_and_tells_the_agent_to_ask(self):
        result = self.run_tool("lookup", "net revenue")
        self.assertEqual(result.returncode, 1)
        self.assertIn("ask the user", result.stdout)


class TestUsesAndCheck(OntologyCase):
    def test_uses_lists_terms_and_near_misses(self):
        self.add_gross_profit("on a quote line", "a.b", "--not", "a.margin")
        self.assertIn("uses a.b", self.run_tool("uses", "a.b").stdout)
        self.assertIn("is a near miss for a.margin", self.run_tool("uses", "a.margin").stdout)

    def test_check_flags_a_term_with_no_field(self):
        self.run_tool("add", "margin", "--means", "m", "--when", "always")
        result = self.run_tool("check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("has no field", result.stdout)

    def test_check_passes_and_counts_drafted(self):
        self.add_gross_profit()
        self.assertIn("ok 1 terms, 1 drafted", self.run_tool("check").stdout)


if __name__ == "__main__":
    unittest.main()
