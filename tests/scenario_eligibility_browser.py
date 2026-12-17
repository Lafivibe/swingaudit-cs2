import json
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
 browser=p.chromium.launch(channel='chrome',headless=True)
 page=browser.new_page(); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto('http://127.0.0.1:7861/#/scenarios');page.wait_for_load_state('networkidle')
 select=page.get_by_label('未来赛事',exact=True);select.wait_for()
 catalog=page.request.get('http://127.0.0.1:7861/api/upcoming-events').json()
 for e in catalog['events']:
  select.select_option(e['id'])
  opts=page.get_by_label('选手 1',exact=True).locator('option').evaluate_all('(els)=>els.map(e=>e.value)')
  allowed={p['player_id'] for r in e['rosters'] for p in r['players'] if p['player_id']}
  assert set(opts)<=allowed and opts,(e['id'],opts)
  assert ('donk' in opts)==(e['id']!='iem-beijing-2026')
  print(e['id'],len(opts),'eligible players')
 select.select_option('blast-rivals-hong-kong-2026')
 page.get_by_label('假设 MVP 得主',exact=True).select_option('donk')
 select.select_option('iem-beijing-2026')
 assert page.get_by_label('假设 MVP 得主',exact=True).input_value()==''
 assert 'donk' not in page.get_by_label('假设 MVP 得主',exact=True).locator('option').evaluate_all('(es)=>es.map(e=>e.value)')
 page.get_by_label('假设 MVP 得主',exact=True).select_option('m0nesy')
 with page.expect_response('**/api/scenarios',timeout=60000) as res:
  page.get_by_role('button',name='推演这条 If 线',exact=True).click()
 assert res.value.ok,res.value.text()
 assert res.value.json()['assumption_manifest'][0]['mvp_player']=='m0nesy'
 page.get_by_role('heading',name='如果这些假设成立',exact=True).wait_for()
 saved={'type':'scenario','mode':'future_events','year':'2026','events':[{'event_id':'iem-beijing-2026','mvp_player':'donk','players':[{'player_id':'donk','rating':'1.5','maps':'10','team':'Spirit','team_place':'冠军'},{'player_id':'m0nesy','rating':'1.4','maps':'10','team':'Old team','team_place':'亚军'}]}]}
 def restore_bootstrap(route):
  response=route.fetch(); data=response.json()
  data['records']=[{'id':'eligibility-test','title':'名单校验测试','created_at':'2026-11-03','payload':saved}]
  route.fulfill(response=response,json=data)
 page.route('**/api/bootstrap',restore_bootstrap)
 page.goto('http://127.0.0.1:7861/#/research');page.reload();page.wait_for_load_state('networkidle')
 page.get_by_role('button',name='继续研究',exact=True).first.click()
 page.get_by_label('未来赛事',exact=True).wait_for()
 assert page.get_by_label('选手 1',exact=True).input_value()=='m0nesy'
 assert page.get_by_label('队伍 1',exact=True).inner_text()=='Falcons'
 assert page.get_by_label('假设 MVP 得主',exact=True).input_value()==''
 assert page.get_by_label('选手 2',exact=True).count()==0
 assert not errors,errors
 print('PASS: three event pools, MVP cleanup, actual backend simulation; no page errors')
 browser.close()
