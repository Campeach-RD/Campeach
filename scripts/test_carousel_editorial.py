import importlib.util
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image
from carousel_editorial import exact_crop, editorial, render_slide

spec = importlib.util.spec_from_file_location('pipeline', Path(__file__).with_name('cloud-daily-carousel.py'))
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)

class Response:
    def __init__(self, items=None, content=b''):
        self.items, self.content = items, content
    def json(self): return {'files': self.items}
    def raise_for_status(self): pass

def item(id, name, typ='image/jpeg'):
    return {'id':id,'name':name,'mimeType':typ}

class Drive:
    def __init__(self):
        self.read = []
    def get(self,url,params,timeout):
        if params.get('q'):
            root = params['q'].split("'")[1]
            if root == pipeline.FOLDERS['monsenor']:
                return Response([item('A','Fotos','application/vnd.google-apps.folder'),item('X','captura.jpg')])
            if root == 'A':
                return Response([item(x,x+'.jpg') for x in ('small','old','a','b','c','d')] + [item('film','clip.mp4','video/mp4')])
            return Response([])
        id = url.split('/')[-1].split('?')[0]
        self.read.append(id)
        data = BytesIO()
        Image.new('RGB',(780,1087) if id=='small' else (1350,1600)).save(data,'JPEG')
        return Response(content=data.getvalue())

class Tests(unittest.TestCase):
    def test_exif_and_minimum(self):
        with self.assertRaises(ValueError): exact_crop(Image.new('RGB', (1447,1087)))
        source = Image.new('RGB', (1500,1100)); source.getexif()[274] = 6
        self.assertEqual(exact_crop(source).size,(1080,1350))
    def test_four_photos_and_info(self):
        drive=Drive()
        with TemporaryDirectory() as folder, patch.object(pipeline,'ROOT',Path(folder)), patch.object(pipeline,'OUTPUT',Path(folder)/'public'):
            result=pipeline.generate(drive,['ocoa','monsenor'],[{'campId':'monsenor','files':['old']}],
                {'camps':[{'id':'ocoa','name':'Ocoa','location':'Ocoa'},{'id':'monseñor','name':'Monseñor','location':'Bonao'}]}, '2026-12-18')
            self.assertEqual(result['campId'],'monsenor')
            self.assertEqual(result['files'],['a','b','c','d'])
            self.assertNotIn('X',drive.read)
            self.assertNotIn('film',drive.read)
            self.assertNotIn('old',drive.read)
            self.assertIn('Comenta INFO',result['caption'])
            self.assertNotIn('RD$',result['caption'])
            for path in result['outputs']:
                with Image.open(Path(folder)/path) as img: self.assertEqual(img.size,(1080,1350))
    def test_duplicate_and_relocation(self):
        with self.assertRaises(ValueError):
            pipeline.generate(None,[],[{'date':'2026-12-18','instagramMediaId':'1'}],None,'2026-12-18')
        self.assertNotIn('jarabacoa',pipeline.PRIORITY)
    def test_unverified_features_omitted(self):
        p=editorial('bonao','Bonao','Bejuco Aplastado')
        self.assertEqual(p['icons'],())
        self.assertNotIn('restaurante',p['caption'])

    def test_ocoa_uses_specific_sourced_details(self):
        p=editorial('ocoa','Ocoa','Rancho Arriba')
        self.assertEqual(tuple(label for _,label in p['icons']), ('Baños', 'Fogón', 'Río'))
        self.assertTrue(all(icon_id is None for icon_id,_ in p['icons']))
        self.assertIn('Lleva tus alimentos',p['caption'])
        self.assertNotIn('RD unittest.main()
,p['caption'])

if __name__=='__main__': unittest.main()
