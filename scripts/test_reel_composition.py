import unittest
from html.parser import HTMLParser
from reel_composition import build_composition, display_copy
from reel_elevenlabs import aligned_segments

class Headings(HTMLParser):
    def __init__(self):
        super().__init__(); self.active=False; self.text=[]; self.tags=[]
    def handle_starttag(self,tag,attrs):
        if tag=='h1': self.active=True
        elif self.active: self.tags.append(tag)
    def handle_endtag(self,tag):
        if tag=='h1': self.active=False
    def handle_data(self,data):
        if self.active: self.text.append(data)

class ReelRegressionTests(unittest.TestCase):
    def test_price_whitespace_is_one_text_node(self):
        # Inline-block per-word HTML is the real published regression.
        phrase='Desde RD$700 por noche; camping no incluye equipos'
        doc=build_composition([[phrase,'Tarifa de referencia']],[{'start':0}],32,1,None,False)
        parser=Headings(); parser.feed(doc)
        self.assertEqual(parser.text,['RD$700'])
        self.assertEqual(parser.tags,[])
        self.assertIn(phrase,doc)
        self.assertNotIn('class="word"',doc)
    def test_el_valle_price_unit_is_visible_in_label_and_full_body(self):
        from content_strategy import editorial_price
        phrase = editorial_price({'id':'el-valle','priceNote':'Desde RD$700 por noche'})
        label, amount, detail = display_copy([phrase, 'Tarifa de referencia'], 2)
        self.assertEqual(amount, 'RD$700')
        self.assertEqual(label, 'REFERENCIA · POR ADULTO / NOCHE')
        self.assertEqual(detail, 'RD$700 por adulto por noche llevando tu carpa')
        doc = build_composition([[phrase, 'Tarifa de referencia']], [{'start':0}], 32, 1, None, False)
        self.assertIn(label, doc)
        self.assertIn(detail, doc)

    def test_hook_spaces_and_html_escaping(self):
        title='Camping & playa: ¿vamos juntos?'
        parser=Headings();parser.feed(build_composition([[title,'El Valle']],[{'start':0}],32,1,None,False))
        self.assertEqual(parser.text,[title])
    def test_unknown_price_format_keeps_all_conditions(self):
        original='Cotizar según grupo; sin equipos'
        self.assertEqual(display_copy([original,'Confirmar'],2)[1:],(original,'Confirmar'))
    def test_only_narration_is_audible_when_music_disabled(self):
        class Media(HTMLParser):
            def __init__(self): super().__init__(); self.videos=[]; self.audio=[]
            def handle_starttag(self,tag,attrs):
                if tag=='video': self.videos.append(dict(attrs))
                if tag=='audio': self.audio.append(dict(attrs))
        parser=Media();parser.feed(build_composition([['Hola mundo','El Valle']],[{'start':0}],32,1,28,False))
        self.assertTrue(parser.videos)
        self.assertTrue(all('muted' in v for v in parser.videos))
        self.assertEqual([a['src'] for a in parser.audio],['assets/voice.wav'])
    def test_story_preserves_price_and_does_not_invent_beach(self):
        from content_strategy import content_plan
        from reel_storytelling import storytelling_segments
        camp={'id':'test','name':'Destino','location':'Interior','tags':['Montaña'],
              'priceNote':'Desde RD$700, sin equipos', 'highlights':['Camping en montaña']}
        plan=content_plan(camp)
        story=storytelling_segments(camp,plan)
        self.assertIn(camp['priceNote'],' '.join(story))
        self.assertNotIn('cerca del mar',' '.join(story))
        self.assertNotIn('playa',' '.join(story).lower())
    def test_voice_access_accepts_free_and_blocks_api_errors(self):
        from unittest.mock import patch, Mock
        from reel_elevenlabs import check_voice_access
        with patch.dict('os.environ',{'ELEVENLABS_API_KEY':'test-key'}):
            with patch('reel_elevenlabs.requests.get',return_value=Mock(status_code=200,json=lambda:{'tier':'free'})):
                self.assertEqual(check_voice_access(),'test-key')
            with patch('reel_elevenlabs.requests.get',return_value=Mock(status_code=401)):
                with self.assertRaisesRegex(RuntimeError,'401'):check_voice_access()
            with patch('reel_elevenlabs.requests.get',return_value=Mock(status_code=200,json=lambda:{'tier':'starter'})):
                self.assertEqual(check_voice_access(),'test-key')
    def test_alignment_preserves_accents_and_segment_boundaries(self):
        texts=['¿Vamos a Samaná?','Comenta INFO.']; chars=list(' '.join(texts))
        alignment={'characters':chars,'character_start_times_seconds':[i*.1 for i in range(len(chars))],
                   'character_end_times_seconds':[(i+1)*.1 for i in range(len(chars))]}
        result=aligned_segments(texts,alignment)
        self.assertEqual(result[1]['start'],(len(texts[0])+1)*.1)
        self.assertEqual(result[-1]['end'],len(chars)*.1)
        alignment['characters'][0]='!'
        with self.assertRaises(RuntimeError): aligned_segments(texts,alignment)

if __name__=='__main__':unittest.main()
