import copy
import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from future_scenarios import simulate_future, upcoming_catalog, season_replay_catalog, simulate_season_replay
import research

TODAY = date(2026, 11, 1)


class FutureScenariosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = research.load_data()

    def body(self):
        return {'mode': 'future_events', 'year': '2026', 'events': [{
            'event_id': 'blast-rivals-hong-kong-2026', 'mvp_player': 'donk', 'players': [
                {'player_id': 'donk', 'rating': 1.5, 'maps': 12, 'team': 'Spirit', 'team_place': '亚军'},
                {'player_id': 'zywoo', 'rating': 1.3, 'maps': 10, 'team': 'Vitality', 'team_place': '冠军', 'evp': True}
            ]}]}

    def run_case(self, body):
        return simulate_future(self.data, body, TODAY)

    def test_append_math_no_mutation_mvp_not_champion_and_unchanged_others(self):
        snapshot = json.dumps(self.data, sort_keys=True)
        r = self.run_case(self.body())
        donk = next(p for p in self.data['seasons']['2026']['players'] if p['id'] == 'donk')
        row = next(p for p in r['rows'] if p['id'] == 'donk')
        base_evs = [p for p in donk['events'] if p.get('period_end') and p['period_end'] < TODAY.isoformat()]
        expected = (sum(p['rating'] * p['maps'] for p in base_evs) + 1.5 * 12) / (sum(p['maps'] for p in base_evs) + 12)
        self.assertEqual(row['after_rating'], round(expected, 4))
        self.assertEqual(row['after_mvp'], row['before_mvp'] + 1)
        self.assertEqual(row['after_maps'], row['before_maps'] + 12)
        self.assertEqual(r['assumption_manifest'][0]['players'][0]['team_place'], '亚军')
        for p in r['rows']:
            if p['id'] not in ('donk', 'zywoo'):
                self.assertEqual(p['before'], p['after'])
                self.assertEqual(p['before_mvp'], p['after_mvp'])
        self.assertEqual(json.dumps(self.data, sort_keys=True), snapshot)

    def test_multiple_events_accumulate_and_repeat_is_deterministic(self):
        b = self.body()
        b['events'].append({**copy.deepcopy(b['events'][0]), 'event_id': 'pgl-major-singapore-2026'})
        r = self.run_case(b)
        p = next(p for p in r['rows'] if p['id'] == 'donk')
        self.assertEqual(p['after_mvp'], p['before_mvp'] + 2)
        self.assertEqual(p['after_maps'], p['before_maps'] + 24)
        self.assertEqual(r, self.run_case(b))

    def test_no_mvp_and_zero_rating_not_silently_defaulted(self):
        b = self.body(); b['events'][0]['mvp_player'] = ''
        b['events'][0]['players'][0]['rating'] = 0
        r = self.run_case(b)
        self.assertEqual(r['assumption_manifest'][0]['players'][0]['rating'], 0)
        self.assertTrue(all(p['before_mvp'] == p['after_mvp'] for p in r['rows']))

    def test_invalid_performance_and_duplicates_rejected(self):
        for field, values in [('rating', [-1, 4, True, '1.5', float('nan'), float('inf'), None]), ('maps', [0, -1, 51, 1.5, True, None])]:
            for val in values:
                with self.subTest(field=field, val=val):
                    b = self.body(); b['events'][0]['players'][0][field] = val
                    with self.assertRaises(ValueError): self.run_case(b)
        b = self.body(); b['events'].append(copy.deepcopy(b['events'][0]))
        with self.assertRaises(ValueError): self.run_case(b)
        b = self.body(); b['events'][0]['players'].append(copy.deepcopy(b['events'][0]['players'][0]))
        with self.assertRaises(ValueError): self.run_case(b)
        b = self.body(); b['events'][0]['mvp_player'] = 'm0nesy'
        with self.assertRaises(ValueError): self.run_case(b)

    def test_started_past_year_and_historical_name_rejected(self):
        b = self.body(); b['year'] = '2025'
        with self.assertRaises(ValueError): self.run_case(b)
        with self.assertRaises(ValueError): simulate_future(self.data, self.body(), date(2026, 11, 16))
        for name, start, end in [('Past event', '2026-10-01', '2026-10-02'), ('Today', '2026-11-01', '2026-11-05'), ('Reverse', '2026-12-10', '2026-12-01'), ('Next year', '2027-01-01', '2027-01-03'), ('IEM Cologne Major 2026', '2026-12-01', '2026-12-05')]:
            b = self.body(); b['events'][0].update(event_id='custom', name=name, start_date=start, end_date=end, tier='Major')
            with self.assertRaises(ValueError): self.run_case(b)
        self.assertNotIn('iem-beijing-2026', [e['id'] for e in upcoming_catalog(date(2026, 11, 9))['events']])

    def test_team_consistency_and_honor_sample(self):
        b = self.body(); b['events'][0]['players'][1]['player_id'] = 'sh1ro'
        with self.assertRaises(ValueError): self.run_case(b)
        b = self.body(); b['events'][0]['players'][0]['team_place'] = '冠军'
        with self.assertRaises(ValueError): self.run_case(b)
        b = self.body(); b['events'][0]['players'][0]['maps'] = 2
        with self.assertRaises(ValueError): self.run_case(b)

    def test_ongoing_catalog_and_rosters(self):
        for day in (2, 3, 8):
            event = upcoming_catalog(date(2026, 11, day))['events'][0]
            self.assertEqual(event['id'], 'iem-beijing-2026')
            self.assertEqual(event['status'], 'ongoing')
        for event, count in zip(upcoming_catalog(TODAY)['events'], (16, 8, 32)):
            self.assertEqual(len(event['rosters']), count)
            self.assertTrue(all(len(r['players']) == 5 for r in event['rosters']))
            ids = [p['player_id'] for r in event['rosters'] for p in r['players'] if p['player_id']]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(set(ids) <= {p['id'] for p in self.data['seasons']['2026']['players']})

    def test_beijing_rejects_donk_even_with_forged_team(self):
        b = self.body(); b['events'][0]['event_id'] = 'iem-beijing-2026'
        b['events'][0]['players'][0]['team'] = 'Falcons'
        with self.assertRaisesRegex(ValueError, '参赛名单'):
            simulate_future(self.data, b, date(2026, 11, 3))

    def test_beijing_ongoing_accepts_roster_and_owns_team(self):
        b = self.body(); e = b['events'][0]
        e.update(event_id='iem-beijing-2026', mvp_player='m0nesy')
        e['players'] = [dict(e['players'][0], player_id='m0nesy', team='Spirit')]
        data = copy.deepcopy(self.data)
        data['seasons']['2026']['events'].append({'name': 'IEM Beijing 2026', 'period_end': '2026-11-08'})
        player = next(p for p in data['seasons']['2026']['players'] if p['id'] == 'm0nesy')
        player['events'].append(dict(player['events'][0], event='IEM Beijing 2026', period_end='2026-11-02'))
        base_excluded = simulate_future(self.data, b, date(2026, 11, 3))['excluded_records']
        r = simulate_future(data, b, date(2026, 11, 3))
        self.assertEqual(r['assumption_manifest'][0]['players'][0]['team'], 'Falcons')
        self.assertEqual(r['excluded_records'], base_excluded + 1)
        with self.assertRaises(ValueError): simulate_future(data, b, date(2026, 11, 9))

    def test_custom_future_schedule_and_input_shape(self):
        b = self.body(); b['events'][0].update(event_id='custom', name='Test future cup', start_date='2026-12-20', end_date='2026-12-22', tier='Major')
        r = self.run_case(b)
        self.assertIsNone(r['assumption_manifest'][0]['source_url'])
        self.assertEqual(r['assumption_manifest'][0]['players'][0]['provenance'], 'user_assumption')
        for events in [[], None, 'bad', [None], [{}]]:
            b = self.body(); b['events'] = events
            with self.assertRaises(ValueError): self.run_case(b)

    def test_future_and_undated_records_excluded_from_baseline(self):
        data = copy.deepcopy(self.data)
        p = next(p for p in data['seasons']['2026']['players'] if p['id'] == 'donk')
        for end in ['2026-12-31', None]:
            p['events'].append({**p['events'][0], 'rating': 3, 'maps': 50, 'period_end': end})
        base_r = self.run_case(self.body())
        r = simulate_future(data, self.body(), TODAY)
        self.assertEqual(r['excluded_records'], base_r['excluded_records'] + 2)
        self.assertEqual(r['rows'], base_r['rows'])


class SeasonReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = research.load_data()

    def test_catalog_covers_all_24_2026_events_with_merged_rosters_and_presets(self):
        cat = season_replay_catalog(self.data, '2026', date(2026, 12, 17))
        self.assertEqual(cat['mode'], 'season_replay')
        self.assertEqual(cat['total_events'], 24)
        self.assertEqual(len(cat['presets']), 4)
        sg = next(e for e in cat['events'] if e['id'] == 'pgl-major-singapore-2026')
        self.assertEqual(sg['actual_mvp_id'], 'molodoy')
        self.assertEqual(sg['actual_winner'], 'FURIA')
        self.assertGreaterEqual(len(sg['eligible_players']), 140)

    def test_zero_change_identity_produces_zero_delta(self):
        cat = season_replay_catalog(self.data, '2026', date(2026, 12, 17))
        sg = next(e for e in cat['events'] if e['id'] == 'pgl-major-singapore-2026')
        body = {
            'mode': 'season_replay',
            'year': '2026',
            'events': [{
                'event_id': sg['id'],
                'mvp_player': sg['actual_mvp_id'],
                'players': [
                    {
                        'player_id': p['player_id'],
                        'rating': p['rating'],
                        'maps': p['maps'],
                        'team': p['team'],
                        'team_place': p['team_place'],
                        'evp': p['award'] == 'EVP',
                    }
                    for p in sg['actual_players']
                ],
            }],
        }
        r = simulate_season_replay(self.data, body, date(2026, 12, 17))
        self.assertFalse(r['summary']['top1_changed'])
        self.assertTrue(all(row['score_delta'] == 0 and row['change'] == 0 for row in r['rows']))

    def test_mvp_and_champion_reassignment_auto_strips_old_holders(self):
        body = {
            'mode': 'season_replay',
            'year': '2026',
            'events': [{
                'event_id': 'pgl-major-singapore-2026',
                'mvp_player': 'zywoo',
                'players': [
                    {'player_id': 'zywoo', 'rating': 1.48, 'maps': 18, 'team': 'Vitality', 'team_place': '冠军', 'evp': False},
                    {'player_id': 'ropz', 'rating': 1.28, 'maps': 18, 'team': 'Vitality', 'team_place': '冠军', 'evp': True},
                ],
            }],
        }
        r = simulate_season_replay(self.data, body, date(2026, 12, 17))
        zywoo = next(x for x in r['rows'] if x['id'] == 'zywoo')
        molodoy = next(x for x in r['rows'] if x['id'] == 'molodoy')
        self.assertEqual(zywoo['after_mvp'], zywoo['before_mvp'] + 1)
        self.assertEqual(molodoy['after_mvp'], molodoy['before_mvp'] - 1)
        adjs = r['rewritten_events'][0]['auto_adjustments']
        self.assertTrue(any('molodoy' in a and 'MVP' in a for a in adjs))
        self.assertTrue(any('FURIA' in a or '原冠军名次' in a for a in adjs))

    def test_singapore_vitality_preset_syncs_teammates_and_demotes_old_runner_up(self):
        cat = season_replay_catalog(self.data, '2026', date(2026, 12, 17))
        preset = next(p for p in cat['presets'] if p['id'] == 'singapore-vitality')
        r = simulate_season_replay(self.data, {'mode': 'season_replay', 'year': '2026', 'events': preset['events']}, date(2026, 12, 17))
        adjs = r['rewritten_events'][0]['auto_adjustments']
        self.assertTrue(any('yuurih' in a and '亚军' in a for a in adjs))
        self.assertTrue(any(('w0nderful' in a or 'b1t' in a) and '四强' in a for a in adjs))

    def test_all_four_presets_run_deterministically_without_mutating_data(self):
        cat = season_replay_catalog(self.data, '2026', date(2026, 12, 17))
        snapshot = json.dumps(self.data['seasons']['2026']['events'], sort_keys=True)
        for preset in cat['presets']:
            with self.subTest(preset=preset['id']):
                body = {'mode': 'season_replay', 'year': '2026', 'events': preset['events']}
                r1 = simulate_season_replay(self.data, body, date(2026, 12, 17))
                r2 = simulate_season_replay(self.data, body, date(2026, 12, 17))
                self.assertEqual(r1, r2)
                self.assertGreater(r1['summary']['affected_player_count'], 0)
                self.assertGreaterEqual(len(r1['rows']), 20)
        self.assertEqual(json.dumps(self.data['seasons']['2026']['events'], sort_keys=True), snapshot)

    def test_validation_rejects_invalid_replay_inputs(self):
        base_ev = {
            'event_id': 'pgl-major-singapore-2026',
            'mvp_player': 'zywoo',
            'players': [{'player_id': 'zywoo', 'rating': 1.4, 'maps': 16, 'team': 'Vitality', 'team_place': '冠军', 'evp': False}],
        }
        # Duplicate event
        with self.assertRaises(ValueError):
            simulate_season_replay(self.data, {'mode': 'season_replay', 'year': '2026', 'events': [base_ev, copy.deepcopy(base_ev)]})
        # Two champions
        two_champs = copy.deepcopy(base_ev)
        two_champs['players'].append({'player_id': 'donk', 'rating': 1.4, 'maps': 15, 'team': 'Spirit', 'team_place': '冠军', 'evp': False})
        with self.assertRaises(ValueError):
            simulate_season_replay(self.data, {'mode': 'season_replay', 'year': '2026', 'events': [two_champs]})
        # MVP with <3 maps
        low_maps = copy.deepcopy(base_ev)
        low_maps['players'][0]['maps'] = 2
        with self.assertRaises(ValueError):
            simulate_season_replay(self.data, {'mode': 'season_replay', 'year': '2026', 'events': [low_maps]})
        # Invalid rating
        bad_rat = copy.deepcopy(base_ev)
        bad_rat['players'][0]['rating'] = 4.5
        with self.assertRaises(ValueError):
            simulate_season_replay(self.data, {'mode': 'season_replay', 'year': '2026', 'events': [bad_rat]})


if __name__ == '__main__':
    unittest.main()
