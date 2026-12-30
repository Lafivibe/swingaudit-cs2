import io
import json
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import lab_provider
import server

class LabProviderTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.source=self.root/'credentials.py'
        self.source.write_text("API_KEY = 'offline-lab-key'\nraise RuntimeError('Do not execute this file')\n",encoding='utf-8')
        self.config=self.root/'lab.json';self.config.write_text(json.dumps({'base_url':'http://127.0.0.1:12345/v1','credential_source':str(self.source)}),encoding='utf-8')
        self.env=patch.dict(os.environ,{
            'ROUND_LAB_CONFIG':str(self.config),
            'ROUND_LLM_PROVIDER':'',
            'ZHIPU_API_KEY':'',
            'ROUND_ZHIPU_API_KEY':'',
            'ROUND_ZHIPU_CONFIG':'',
        })
        self.default_zhipu=patch.object(lab_provider,'DEFAULT_ZHIPU_CONFIG',self.root/'missing_zhipu.local.json')
        self.env.start();self.default_zhipu.start()
    def tearDown(self):self.default_zhipu.stop();self.env.stop();self.tmp.cleanup()
    def test_credentials_parsed_without_execution_or_exposure(self):
        self.assertEqual(lab_provider.read_config()['api_key'],'offline-lab-key')
        status=lab_provider.provider_status();self.assertTrue(status['configured']);self.assertEqual(status['model'],'qwen3.8-27b')
        self.assertNotIn('offline-lab-key',json.dumps(status))
    def test_active_backend_defaults_to_zhipu_glm4_flash(self):
        self.assertEqual(server.MODEL,'glm-4-flash');self.assertEqual(server.request_chat.__module__,'lab_provider')
        with patch.dict(os.environ, {'ROUND_LAB_CONFIG': '', 'ROUND_LLM_PROVIDER': '', 'ZHIPU_API_KEY': '', 'ROUND_ZHIPU_API_KEY': '', 'ROUND_ZHIPU_CONFIG': ''}):
            status = lab_provider.provider_status()
            self.assertFalse(status['configured'])
            self.assertEqual(status['provider'], 'zhipu')
            self.assertEqual(status['model'], 'glm-4-flash')
            self.assertEqual(status['provider_status'], 'missing_api_key')

    def test_zhipu_env_config_and_protocol(self):
        upstream={'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':'ok'}}]}
        with patch.dict(os.environ, {'ZHIPU_API_KEY': 'zhipu-secret-test', 'ROUND_ZHIPU_MAX_TOKENS': '8192', 'ROUND_LLM_PROVIDER': ''}):
            cfg = lab_provider.read_config()
            self.assertEqual(cfg['provider'], 'zhipu')
            self.assertEqual(cfg['model'], 'glm-4-flash')
            self.assertEqual(cfg['base_url'], 'https://open.bigmodel.cn/api/paas/v4')
            status = lab_provider.provider_status()
            self.assertTrue(status['configured'])
            self.assertEqual(status['provider'], 'zhipu')
            self.assertEqual(status['model'], 'glm-4-flash')
            self.assertNotIn('zhipu-secret-test', json.dumps(status))
            with patch('lab_provider.urllib.request.build_opener') as factory:
                factory.return_value.open.side_effect = [
                    io.BytesIO(json.dumps(upstream).encode()),
                    io.BytesIO(json.dumps(upstream).encode()),
                ]
                lab_provider.request_chat([{'role':'user','content':'test'}], server.TOOLS, require_tool=True)
                p1 = json.loads(factory.return_value.open.call_args_list[0].args[0].data)
                self.assertEqual(p1['model'], 'glm-4-flash')
                self.assertEqual(p1['tool_choice'], 'auto')
                self.assertEqual(p1['max_tokens'], 4096)
                self.assertNotIn('chat_template_kwargs', p1)
                self.assertIn('tools', p1)

                lab_provider.request_chat([{'role':'user','content':'final'}], server.TOOLS, force_text=True)
                p2 = json.loads(factory.return_value.open.call_args_list[1].args[0].data)
                self.assertNotIn('tools', p2)
                self.assertNotIn('tool_choice', p2)
                self.assertNotIn('chat_template_kwargs', p2)

    def test_zhipu_local_json_config(self):
        zcfg = self.root / 'zhipu.local.json'
        zcfg.write_text(json.dumps({'api_key': 'zhipu-file-key'}), encoding='utf-8')
        with patch.dict(os.environ, {'ROUND_ZHIPU_CONFIG': str(zcfg), 'ZHIPU_API_KEY': '', 'ROUND_ZHIPU_API_KEY': '', 'ROUND_LLM_PROVIDER': ''}):
            cfg = lab_provider.read_config()
            self.assertEqual(cfg['provider'], 'zhipu')
            self.assertEqual(cfg['api_key'], 'zhipu-file-key')
            self.assertEqual(cfg['model'], 'glm-4-flash')
            self.assertEqual(cfg['base_url'], 'https://open.bigmodel.cn/api/paas/v4')

    def test_agent_tool_nudge_recovers_when_model_skips_tool_once(self):
        call = {'id': 'c1', 'type': 'function', 'function': {'name': 'T1_multi_tier_query', 'arguments': '{"year":"2026","query":"donk","kind":"players"}'}}
        turns = [{'content': '直接猜一个结论'}, {'tool_calls': [call]}, {'content': '根据收录记录进行比较。'}]
        with patch.dict(os.environ, {'ZHIPU_API_KEY': 'zhipu-test-key', 'ROUND_LLM_PROVIDER': ''}), patch('server.request_chat', side_effect=turns) as chat, patch('server.execute_controlled_tool', return_value={'results': [{'name': 'donk', 'maps': 30}]}):
            result = server.agent('donk', '2026')
            self.assertEqual(len(result['tools']), 1)
            self.assertEqual(chat.call_count, 3)
            self.assertEqual(result['model'], 'glm-4-flash')
            self.assertEqual(result['answer'], '根据收录记录进行比较。')

        # Second consecutive skip must stop nudging and reject with RuntimeError
        with patch.dict(os.environ, {'ZHIPU_API_KEY': 'zhipu-test-key', 'ROUND_LLM_PROVIDER': ''}), patch('server.request_chat', side_effect=[{'content': None}, {'content': '仍然不查数'}]) as chat2:
            with self.assertRaisesRegex(RuntimeError, 'no evidence'):
                server.agent('donk', '2026')
            self.assertEqual(chat2.call_count, 2)
    def test_protocol_and_reasoning_filter(self):
        upstream={'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':'ok','reasoning_content':'private'}}]}
        with patch('lab_provider.urllib.request.build_opener') as factory:
            factory.return_value.open.return_value=io.BytesIO(json.dumps(upstream).encode())
            result=lab_provider.request_chat([{'role':'user','content':'test'}],server.TOOLS,True)
            request=factory.return_value.open.call_args.args[0];payload=json.loads(request.data)
            self.assertEqual(payload['model'],'qwen3.8-27b');self.assertEqual(payload['tool_choice'],'required')
            self.assertFalse(payload['chat_template_kwargs']['enable_thinking']);self.assertNotIn('reasoning_content',result)
    def test_unavailable_credentials_actionable(self):
        self.source.write_text('API_KEY = None',encoding='utf-8')
        with self.assertRaises(lab_provider.ProviderNotConfigured):lab_provider.request_chat([])

class AgentLoadingRegressionTests(unittest.TestCase):
    def test_truncated_and_filtered_responses_are_rejected(self):
        for reason, hint in [('length', '内容过长'), ('content_filter', '换一种表述')]:
            upstream = {'choices': [{'finish_reason': reason, 'message': {'content': 'partial'}}]}
            with patch('lab_provider.read_config', return_value={'base_url': 'http://localhost/v1', 'api_key': 'test'}), patch('lab_provider.urllib.request.build_opener') as factory:
                factory.return_value.open.return_value = io.BytesIO(json.dumps(upstream).encode())
                with self.assertRaisesRegex(lab_provider.ProviderError, hint):
                    lab_provider.request_chat([])

    def test_remaining_deadline_caps_provider_timeout(self):
        upstream = {'choices': [{'finish_reason': 'stop', 'message': {'content': 'ok'}}]}
        with patch('lab_provider.read_config', return_value={'base_url': 'http://localhost/v1', 'api_key': 'test'}), patch('lab_provider.urllib.request.build_opener') as factory:
            factory.return_value.open.return_value = io.BytesIO(json.dumps(upstream).encode())
            lab_provider.request_chat([], timeout_seconds=3)
            self.assertAlmostEqual(factory.return_value.open.call_args.kwargs['timeout'], 3, delta=0.05)
            self.assertEqual(json.loads(factory.return_value.open.call_args.args[0].data)['max_tokens'], 8192)

    def test_agent_deadline_prevents_another_model_request(self):
        with patch('server.time.monotonic', side_effect=[0, 111]), patch('server.request_chat') as chat:
            with self.assertRaisesRegex(lab_provider.ProviderError, '超时'):
                server.agent('donk', '2026')
            chat.assert_not_called()

    def test_cancelled_browser_does_not_trigger_another_error_response(self):
        handler = object.__new__(server.Handler)
        with patch.object(handler, 'send_response', side_effect=ConnectionAbortedError):
            handler.send(200, {'answer': 'complete'})

    def test_last_turn_synthesizes_without_tools(self):
        call = {'id': 'c1', 'type': 'function', 'function': {'name': 'T1_multi_tier_query', 'arguments': '{"year":"2026","query":"donk","kind":"players"}'}}
        turns = [{'tool_calls': [{**call, 'id': 'c' + str(i)}]} for i in range(4)] + [{'content': '根据收录记录进行比较。'}]
        with patch('server.request_chat', side_effect=turns) as chat, patch('server.execute_controlled_tool', return_value={'results': [{'name': 'donk', 'maps': 30}]}):
            result = server.agent('donk', '2026')
            self.assertEqual(len(result['tools']), 1)
            self.assertEqual(result['runtime']['cache_hits'], 3)
            self.assertEqual(chat.call_args.args[1], server.TOOLS)
            self.assertTrue(chat.call_args.kwargs['force_text'])
            self.assertFalse(chat.call_args.kwargs['require_tool'])

if __name__=='__main__':unittest.main()
