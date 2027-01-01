import copy
import unittest
from longitudinal import digest
from observed_panel import assess_panel

class Panel(unittest.TestCase):
    def make_rows(self):
        rows=[]
        for i,v in enumerate([50,75,75,75,75]):
            fields={"epochs":v,"batch_size":16}
            rows.append({"scope":"project","method":"UI","id":str(i),
                         "at":f"2027-01-01T10:0{i}:00Z","fields":fields,
                         "receipt_sha256":digest(fields)})
        return rows
    def test_external(self):
        result=assess_panel(self.make_rows())
        self.assertEqual(result["fields"],{"epochs":"structural_drift","batch_size":"stable"})
        self.assertEqual(result["backend"],"unknown")
    def test_missing_field(self):
        rows=self.make_rows()
        del rows[2]["fields"]["epochs"]
        rows[2]["receipt_sha256"]=digest(rows[2]["fields"])
        self.assertEqual(assess_panel(rows)["fields"]["epochs"],"unknown")
    def test_tampering(self):
        rows=self.make_rows()
        for field,value in [("id","0"),("at","2027-01-01T10:00:00Z"),
                             ("method","different"),("receipt_sha256","x")]:
            altered=copy.deepcopy(rows);altered[1][field]=value
            self.assertEqual(assess_panel(altered)["status"],"incomparable")
