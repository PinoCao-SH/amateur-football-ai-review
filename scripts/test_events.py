"""Run with python3 scripts/test_events.py."""
import unittest
from events import compile_events, groups, windows, draft


def event(**kw):
    return dict(dict(id='A',player='4',type='拦截',start=1,at=2,end=4,
                     status='confirmed',identity='背号清晰',evidence='截下横传'),**kw)


def run(*items):
    return compile_events(dict(players={'4':'甲','5':'乙'},events=items),20)


class Tests(unittest.TestCase):
    def test_pending(self):
        result = run(event(player=None,status='pending'),event(id='B',status='rejected'))
        self.assertEqual(len(result['pending']),1)
        self.assertEqual(result['totals'],{})

    def test_invalid(self):
        for change in (dict(player='9'),dict(type='未知'),dict(identity=' '),
                       dict(evidence=''),dict(start=-1),dict(end=21),dict(at=4),
                       dict(at=float('nan')),dict(status='yes')):
            with self.subTest(change=change),self.assertRaises(ValueError):
                run(event(**change))

    def test_duplicate(self):
        for change in (dict(),dict(id='B',at=2.9,type='抢断')):
            with self.assertRaises(ValueError):
                run(event(),event(**change))

    def test_reels(self):
        result = run(event(id='C',start=8,at=9,end=10),event(),
                     event(id='B',type='推进',player='5',at=3,end=5))
        g = groups(result['events'])
        self.assertEqual([e['count'] for e in g['player-4']],[1,2])
        self.assertEqual(g['player-4'],g['defense'])
        self.assertEqual([w[:2] for w in windows(g['team'])],[[1,5],[8,10]])
        self.assertEqual(result['totals']['5'],{'推进':1})

    def test_scan(self):
        data = draft(dict(source='a.mp4',range=[4,65],candidates=[dict(window=[5,8],center=6)]))
        self.assertEqual(len(data['blocks']),3)
        self.assertEqual(data['blocks'][-1]['end'],65)
        self.assertEqual(compile_events(data,65)['events'],[])


if __name__=='__main__':
    unittest.main()
