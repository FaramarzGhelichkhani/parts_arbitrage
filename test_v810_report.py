import json,sqlite3,unittest
from v810_report import diagnostics,COLUMNS
class ReportTest(unittest.TestCase):
    def test_source_level_nonexclusive_counts(self):
        db=sqlite3.connect(':memory:')
        db.executescript('CREATE TABLE config(k,v); CREATE TABLE source(url,body); CREATE TABLE v8_results(url,status); CREATE TABLE v88_result_policy(url,policy); CREATE TABLE v8_decisions(url,pid,stage,result);')
        db.execute('INSERT INTO config VALUES(?,?)',('v89_recent_scope:new',json.dumps({'urls':['b']})))
        for u,s in [('a','MATCHED'),('b','REVIEW')]:
            db.execute('INSERT INTO source VALUES(?,?)',(u,json.dumps({'brand':'X'})));db.execute('INSERT INTO v8_results VALUES(?,?)',(u,s));db.execute('INSERT INTO v88_result_policy VALUES(?,?)',(u,'new'))
        d={'brand':'same','part_type':'same','vehicle':'compatible','identity_confirmed':True,'package_comparable':False,'conflicts':[]}
        db.executemany('INSERT INTO v8_decisions VALUES(?,?,?,?)',[('b','1','summary',json.dumps({'brand':'unknown'})),('b','1','detail',json.dumps(d)),('b','2','detail',json.dumps(d))])
        rows=[dict(zip(COLUMNS,r)) for r in diagnostics(db,'new',lambda s:s)]
        self.assertEqual(len(rows),2); self.assertEqual(rows[0]['source_count'],2);self.assertEqual(rows[0]['identity_only'],1);self.assertEqual(rows[0]['matched'],1);self.assertEqual(rows[1]['source_count'],1);self.assertEqual(rows[1]['same_brand_part_fitment'],1);self.assertEqual(rows[1]['unknown_brand_part_fitment'],0)
        db.close()
