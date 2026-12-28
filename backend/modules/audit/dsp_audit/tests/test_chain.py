import unittest

from dsp_audit.core import GENESIS, entry_hash, scrub_detail, verify_chain


def make(n):
    out, prev = [], GENESIS
    for i in range(1, n + 1):
        f = {"seq": i, "at": f"2026-01-0{i}T00:00:00+00:00", "actor_id": "u", "actor_name": "owner",
             "action": "x.y", "target_type": "", "target_id": "", "detail": {"n": i}, "ip": ""}
        h = entry_hash(prev, f)
        out.append({**f, "prev_hash": prev, "hash": h})
        prev = h
    return out


class ChainTests(unittest.TestCase):
    def test_empty_and_good_chain_pass(self):
        self.assertTrue(verify_chain([]).ok)
        r = verify_chain(make(5))
        self.assertTrue(r.ok)
        self.assertEqual(r.checked, 5)

    def test_changed_entry_is_found(self):
        rows = make(5)
        rows[2]["detail"] = {"n": 99}
        r = verify_chain(rows)
        self.assertFalse(r.ok)
        self.assertEqual(r.bad_seq, 3)

    def test_removed_middle_entry_is_found(self):
        rows = make(5)
        del rows[2]
        r = verify_chain(rows)
        self.assertFalse(r.ok)
        self.assertEqual(r.bad_seq, 4)

    def test_removed_first_entry_is_found(self):
        rows = make(3)[1:]
        self.assertFalse(verify_chain(rows).ok)

    def test_entry_rewritten_with_a_new_hash_still_breaks_the_next_one(self):
        rows = make(4)
        rows[1]["detail"] = {"n": 99}
        rows[1]["hash"] = entry_hash(rows[1]["prev_hash"], rows[1])
        r = verify_chain(rows)
        self.assertFalse(r.ok)
        self.assertEqual(r.bad_seq, 3)

    def test_secret_named_values_are_hidden_everywhere(self):
        out = scrub_detail({"password": "x", "new_pin": "1234", "Token": "t", "role": "cashier",
                            "nested": {"api_key": "k", "ok": 1}, "list": [{"secret": "s"}]})
        self.assertEqual(out["password"], "[hidden]")
        self.assertEqual(out["new_pin"], "[hidden]")
        self.assertEqual(out["Token"], "[hidden]")
        self.assertEqual(out["nested"], {"api_key": "[hidden]", "ok": 1})
        self.assertEqual(out["list"], [{"secret": "[hidden]"}])
        self.assertEqual(out["role"], "cashier")


if __name__ == "__main__":
    unittest.main()
