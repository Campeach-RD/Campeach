import importlib.util
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch
from PIL import Image, ImageDraw, ImageEnhance
import hashlib
import random
from carousel_editorial import exact_crop, editorial, render_slide
from daily_reservations import ClaimConflict, empty_reservation, proposed_claim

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

def source_image(ident,size=(1350,1600)):
    # Spatially distinct deterministic test fixtures, not published media.
    rng=random.Random(str(ident))
    im=Image.new("RGB",size)
    draw=ImageDraw.Draw(im)
    for y in range(12):
        for x in range(12):
            value=rng.randrange(35,230)
            draw.rectangle((size[0]*x//12,size[1]*y//12,size[0]*(x+1)//12,size[1]*(y+1)//12),
                           fill=(value,value,value))
    return im

def synthetic_signatures(ids):
    return {id_:{"sha256":hashlib.sha256(id_.encode()).hexdigest(),
                "md5":hashlib.md5(id_.encode(),usedforsecurity=False).hexdigest(),
                "dhash":value*16}
            for id_,value in zip(ids,("0","f","a","5"))}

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
        source_image(id,(780,1087) if id=='small' else (1350,1600)).save(data,'JPEG')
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
                {'camps':[{'id':'ocoa','name':'Ocoa','location':'Ocoa','pdfUrl':'unavailable'},{'id':'monseñor','name':'Monseñor','location':'Bonao','pdfUrl':'verified'}]}, '2026-12-18', ficha_available=lambda url: url == 'verified')
            self.assertEqual(result['campId'],'monsenor')
            self.assertEqual(result['files'],['a','b','c','d'])
            self.assertNotIn('X',drive.read)
            self.assertNotIn('film',drive.read)
            self.assertNotIn('old',drive.read)
            self.assertIn('Comenta INFO',result['caption'])
            self.assertNotIn('RD$',result['caption'])
            for path in result['outputs']:
                with Image.open(Path(folder)/path) as img: self.assertEqual(img.size,(1080,1350))
    def test_no_ficha_no_render(self):
        drive = Drive()
        with self.assertRaisesRegex(RuntimeError, 'ficha pública'):
            pipeline.generate(drive, ['monsenor'], [],
                {'camps': [{'id':'monseñor', 'name':'Monseñor', 'location':'Bonao'}]},
                '2026-12-19', ficha_available=lambda url: False)
        self.assertEqual(drive.read, [])

    def test_anonymous_pdf_probe(self):
        url = 'https://drive.google.com/file/d/test-file/preview'
        with patch.object(pipeline.requests, 'get') as get:
            response = MagicMock()
            get.return_value.__enter__.return_value = response
            response.status_code = 200
            response.raw.read.return_value = b'<html'
            self.assertFalse(pipeline.public_ficha_available(url))
            response.status_code = 206
            response.raw.read.return_value = b'%PDF-'
            self.assertTrue(pipeline.public_ficha_available(url))
            response.status_code = 404
            self.assertFalse(pipeline.public_ficha_available(url))
            get.side_effect = pipeline.requests.Timeout
            self.assertFalse(pipeline.public_ficha_available(url))
            get.reset_mock()
            self.assertFalse(pipeline.public_ficha_available('https://example.com/test'))
            get.assert_not_called()

    def test_duplicate_and_relocation(self):
        with self.assertRaises(ValueError):
            pipeline.generate(None,[],[{'date':'2026-12-18','instagramMediaId':'1'}],None,'2026-12-18')
        self.assertNotIn('jarabacoa',pipeline.PRIORITY)
    def test_generation_requires_vetted_destinations(self):
        drive=Drive()
        with self.assertRaisesRegex(RuntimeError, 'ficha pública'):
            pipeline.generate(drive, ['jarabacoa','bonao','hato-mayor'], [],
                {'camps': [{'id':'ocoa','name':'Ocoa','location':'Rancho Arriba','pdfUrl':'valid'}]},
                '2026-12-24', ficha_available=lambda _: True)
        self.assertEqual(drive.read, [])

    def test_final_candidate_and_recent_duplicate_guard(self):
        day=date(2026,12,24)
        reel={"format":"reel","receiptSource":"reel-history.json","campId":"el-valle",
              "publicationDate":day.isoformat(),"instagramMediaId":"today-reel"}
        result={"date":day.isoformat(),"campId":"santiago","strategyVersion":pipeline.STRATEGY,
                "outputs":[f"public/carousels/{day.isoformat()}-santiago-{n:02}.jpg" for n in range(1,5)],
                "files":["a","b","c","d"]}
        self.assertEqual(pipeline.eligible_order([],[],day), [])
        self.assertNotIn("el-valle", pipeline.eligible_order([reel],[],day))
        self.assertEqual(pipeline.eligible_order([reel],[],day,"el-valle"), [])
        self.assertTrue(pipeline.verify_candidate(result,[reel],day))
        for late in (
            {"format":"carousel","campId":"monsenor","publicationDate":day.isoformat(),"instagramMediaId":"late"},
            {"format":"reel","campId":"santiago","publicationDate":day.isoformat(),"instagramMediaId":"late"},
            {"format":"reel","campId":"santiago","publicationDate":"2026-12-23","instagramMediaId":"late"}
        ):
            with self.assertRaises(RuntimeError):
                pipeline.verify_candidate(result,[reel,late],day)
        for invalid in (dict(result,strategyVersion="legacy"), dict(result,files=["a"]*4),
                        dict(result,date="2026-12-23"), dict(result,campId="jarabacoa")):
            with self.assertRaises(RuntimeError):
                pipeline.verify_candidate(invalid,[reel],day)

    def test_restored_ocoa_is_eligible_only_after_pdf_repair_and_never_duplicates(self):
        day=date(2026,12,24)
        reel={"format":"reel","receiptSource":"reel-history.json","campId":"el-valle",
              "publicationDate":day.isoformat(),"instagramMediaId":"synthetic-test-reel"}
        result={"date":day.isoformat(),"campId":"ocoa","strategyVersion":pipeline.STRATEGY,
                "outputs":[f"public/carousels/{day.isoformat()}-ocoa-{n:02}.jpg" for n in range(1,5)],
                "files":["a","b","c","d"]}
        self.assertEqual(pipeline.eligible_order([reel],[],day,"ocoa"),["ocoa"])
        self.assertTrue(pipeline.verify_candidate(result,[reel],day))
        for receipt in (
            {"format":"reel","campId":"ocoa","publicationDate":"2026-12-23","instagramMediaId":"prior"},
            {"format":"carousel","campId":"ocoa","publicationDate":day.isoformat(),"instagramMediaId":"existing"},
            {"format":"reel","campId":"ocoa","publicationDate":day.isoformat(),"instagramMediaId":"existing"},
        ):
            self.assertEqual(pipeline.eligible_order([reel,receipt],[],day,"ocoa"),[])
            with self.assertRaises(RuntimeError):
                pipeline.verify_candidate(result,[reel,receipt],day)
        previous=date(2026,12,23)
        self.assertEqual(pipeline.eligible_order([dict(reel,publicationDate=previous.isoformat())],[],previous,"ocoa"),[])
        self.assertFalse(pipeline.original_candidate('ocoa','Copia de P1040225 (1).JPG'))
        self.assertFalse(pipeline.original_candidate('ocoa','reel-final.jpg'))
        self.assertTrue(pipeline.original_candidate('ocoa','P1040225 (1).JPG'))
        self.assertTrue(pipeline.original_candidate('ocoa','20250119_124801.jpg'))

    def test_ocoa_prefers_camera_originals_and_skips_copies(self):
        ids=pipeline.PREFERRED_PHOTOS['ocoa']
        class OcoaDrive:
            def __init__(self): self.read=[]
            def get(self,url,params,timeout):
                if params.get('q'):
                    root=params['q'].split("'")[1]
                    if root==pipeline.FOLDERS['ocoa']:
                        return Response([item('O','Fotos','application/vnd.google-apps.folder')])
                    if root=='O':
                        return Response([item('copy','Copia de P1040225 (1).JPG'),item('export','000 social export.jpg')]
                            +[item(id_,f'P1040{n} (1).JPG') for n,id_ in enumerate(reversed(ids))])
                    return Response([])
                id_=url.split('/')[-1].split('?')[0]
                self.read.append(id_)
                data=BytesIO()
                im=source_image(id_,(1800,2200))
                im.getexif()[271]='Panasonic'; im.getexif()[272]='DMC-G7'
                im.save(data,'JPEG',exif=im.getexif())
                return Response(content=data.getvalue())
        drive=OcoaDrive()
        with TemporaryDirectory() as folder, patch.object(pipeline,'ROOT',Path(folder)), patch.object(pipeline,'OUTPUT',Path(folder)/'public'):
            result=pipeline.generate(drive,['ocoa'],[],
                {'camps':[{'id':'ocoa','name':'Ocoa','location':'Rancho Arriba','pdfUrl':'verified'}]},
                '2026-12-24', ficha_available=lambda url: True)
            self.assertEqual(result['files'],list(ids))
            self.assertEqual(drive.read,list(ids))
            self.assertIn('río y cascada cercanos',result['caption'])
            self.assertIn('tarifa final y disponibilidad',result['caption'])
            self.assertNotIn('RD$',result['caption'])

    def test_final_slot_without_reel_receipt_requires_claim_and_excludes_planned_camp(self):
        day=date(2026,12,25)
        state=empty_reservation(day)
        self.assertEqual(pipeline.eligible_order([],[],day,reservation=state),[])
        fallback=pipeline.eligible_order([],[],day,reservation=state,
                    planned_reel="monsenor",allow_without_reel=True)
        self.assertIn("ocoa",fallback)
        self.assertNotIn("monsenor",fallback)
        result={"date":day.isoformat(),"campId":"ocoa","strategyVersion":pipeline.STRATEGY,
                "outputs":[f"public/carousels/{day.isoformat()}-ocoa-{n:02}.jpg" for n in range(1,5)],
                "files":["a","b","c","d"],"sourcePhotoHashes":synthetic_signatures(["a","b","c","d"])}
        with self.assertRaises(ClaimConflict):
            pipeline.verify_candidate(result,[],day,reservation=state,allow_without_reel=True)
        claim=proposed_claim(state,[],day,"carousel","ocoa")
        self.assertEqual(pipeline.eligible_order([],[],day,reservation=claim,
                    planned_reel="ocoa",allow_without_reel=True),["ocoa"])
        self.assertTrue(pipeline.verify_candidate(result,[],day,reservation=claim,
                    allow_without_reel=True,require_reservation=True))
        late={"format":"reel","campId":"ocoa","publicationDate":day.isoformat(),
              "instagramMediaId":"TEST-late","receiptSource":"reel-history.json"}
        with self.assertRaises(RuntimeError):
            pipeline.verify_candidate(result,[late],day,reservation=claim,
                    allow_without_reel=True,require_reservation=True)

    def test_confirmed_cinematic_receipt_remains_ordinary_carousel_route(self):
        day=date(2026,12,25)
        reel={"format":"reel","receiptSource":"reel-history.json","campId":"ocoa",
              "publicationDate":day.isoformat(),"instagramMediaId":"TEST-real-receipt",
              "strategyVersion":"2026-12-24-cinematic-matched"}
        state=empty_reservation(day)
        self.assertNotIn("ocoa",pipeline.eligible_order([reel],[],day,reservation=state))
        self.assertIn("el-valle",pipeline.eligible_order([reel],[],day,reservation=state))
        claim=proposed_claim(state,[reel],day,"carousel","el-valle")
        self.assertEqual(pipeline.eligible_order([reel],[],day,reservation=claim),["el-valle"])
        self.assertEqual(pipeline.eligible_order([reel],[],day,"monsenor",reservation=claim),[])

    def test_generator_skips_race_loser_before_rendering(self):
        class MultipleDrive:
            def __init__(self): self.read=[]
            def get(self,url,params,timeout):
                if params.get('q'):
                    root=params['q'].split("'")[1]
                    for camp in ("villa-altagracia","monsenor"):
                        if root==pipeline.FOLDERS[camp]:
                            return Response([item(camp+'-folder','Fotos','application/vnd.google-apps.folder')])
                        if root==camp+'-folder':
                            return Response([item(camp+str(i),f'photo-{i}.jpg') for i in range(4)])
                    return Response([])
                ident=url.split('/')[-1].split('?')[0]
                self.read.append(ident)
                data=BytesIO();source_image(ident).save(data,'JPEG')
                return Response(content=data.getvalue())
        calls=[]
        def claim(camp):
            calls.append(camp)
            return camp=="monsenor"
        with TemporaryDirectory() as folder,patch.object(pipeline,'ROOT',Path(folder)),patch.object(pipeline,'OUTPUT',Path(folder)/'public'):
            result=pipeline.generate(MultipleDrive(),["villa-altagracia","monsenor"],[],
                 {"camps":[{"id":"villa-altagracia","name":"Eco","location":"Villa Altagracia","pdfUrl":"valid"},
                           {"id":"monseñor","name":"Monseñor","location":"Bonao","pdfUrl":"valid"}]},
                 '2026-12-25',ficha_available=lambda _:True,claim_candidate=claim)
            self.assertEqual(calls,["villa-altagracia","monsenor"])
            self.assertEqual(result["campId"],"monsenor")
            self.assertEqual(len(list((Path(folder)/"public").glob("*.jpg"))),4)

    def test_manual_carousel_receipt_excludes_recent_originals(self):
        drive=Drive()
        history=pipeline.merge_manual_photo_history([], [{
            "receiptSource":"manual-publications.json","format":"carousel","campId":"Monseñor",
            "publicationDate":"2026-12-22","files":["old"],"instagramMediaId":"manual"
        }])
        with TemporaryDirectory() as folder, patch.object(pipeline,'ROOT',Path(folder)), patch.object(pipeline,'OUTPUT',Path(folder)/'public'):
            result=pipeline.generate(drive,['monsenor'],history,
                {'camps':[{'id':'monseñor','name':'Monseñor','location':'Bonao','pdfUrl':'verified'}]},
                '2026-12-24', ficha_available=lambda _: True)
            self.assertNotIn("old",result["files"])
            self.assertNotIn("old",drive.read)

    def test_all_history_beyond_twenty_and_remote_manual_receipt(self):
        drive=Drive()
        history=[{"campId":"Monseñor","files":["old"],"instagramMediaId":"very-old"}]
        history += [{"campId":"ocoa","files":[str(n)],"instagramMediaId":str(n)} for n in range(21)]
        with TemporaryDirectory() as folder,patch.object(pipeline,'ROOT',Path(folder)),patch.object(pipeline,'OUTPUT',Path(folder)/'public'):
            result=pipeline.generate(drive,['monsenor'],history,
                {'camps':[{'id':'monseñor','name':'Monseñor','location':'Bonao','pdfUrl':'verified'}]},
                '2027-01-02',ficha_available=lambda _: True)
            self.assertNotIn("old",drive.read)
            self.assertEqual(len(result["sourcePhotoHashes"]),4)
        day=date(2027,1,2)
        result["outputs"]=[f"public/carousels/{day.isoformat()}-monsenor-{n:02}.jpg" for n in range(1,5)]
        old={"format":"carousel","campId":"Monseñor","publicationDate":"2026-10-01",
             "instagramMediaId":"manual-original","files":[result["files"][0]],"receiptSource":"manual-publications.json"}
        claim=proposed_claim(empty_reservation(day),[],day,"carousel","monsenor")
        with self.assertRaisesRegex(RuntimeError,"ya utilizada"):
            pipeline.verify_candidate(result,[old],day,reservation=claim,allow_without_reel=True,require_reservation=True)
        old["files"]=["different-drive-id"]
        previous=result["sourcePhotoHashes"][result["files"][0]]
        old["sourcePhotoHashes"]={"different-drive-id":previous}
        with self.assertRaisesRegex(RuntimeError,"idéntica"):
            pipeline.verify_candidate(result,[old],day,reservation=claim,allow_without_reel=True,require_reservation=True)

    def test_skips_drive_checksum_copies_and_same_batch_near_duplicates(self):
        class DuplicateDrive(Drive):
            def get(self,url,params,timeout):
                if params.get('q'):
                    root=params['q'].split("'")[1]
                    if root=="A":
                        digest="a"*32
                        return Response([dict(item("old","old.jpg"),md5Checksum=digest),
                            dict(item("copy-old","000-copy.jpg"),md5Checksum=digest),
                            item("a","a.jpg"),item("dup","a0-duplicate.jpg"),
                            item("near","a1-similar.jpg"),item("b","b.jpg"),item("c","c.jpg"),item("d","d.jpg")])
                    return super().get(url,params,timeout)
                ident=url.split('/')[-1].split('?')[0]
                self.read.append(ident)
                im=source_image("a" if ident in ("dup","near") else ident)
                if ident=="near":
                    im=ImageEnhance.Brightness(im).enhance(.90)
                data=BytesIO();im.save(data,"JPEG")
                return Response(content=data.getvalue())
        drive=DuplicateDrive()
        with TemporaryDirectory() as folder,patch.object(pipeline,'ROOT',Path(folder)),patch.object(pipeline,'OUTPUT',Path(folder)/'public'):
            result=pipeline.generate(drive,['monsenor'],[{'campId':'Monseñor','files':['old']}],
                {'camps':[{'id':'monseñor','name':'Monseñor','location':'Bonao','pdfUrl':'verified'}]},
                '2027-01-02',ficha_available=lambda _: True)
            self.assertEqual(result["files"],["a","b","c","d"])
            self.assertNotIn("copy-old",drive.read)
            self.assertIn("near",drive.read)

    def test_insufficient_unique_photos_safely_rotates(self):
        class RotateDrive:
            def get(self,url,params,timeout):
                if params.get("q"):
                    root=params["q"].split("'")[1]
                    for camp in ("villa-altagracia","monsenor"):
                        if root==pipeline.FOLDERS[camp]:
                            return Response([item(camp+"-folder","Fotos","application/vnd.google-apps.folder")])
                        if root==camp+"-folder":
                            return Response([item(camp+str(i),f"photo-{i}.jpg") for i in range(4)])
                    return Response([])
                ident=url.split("/")[-1].split("?")[0]
                data=BytesIO();source_image("same" if ident.startswith("villa-altagracia") else ident).save(data,"JPEG")
                return Response(content=data.getvalue())
        with TemporaryDirectory() as folder,patch.object(pipeline,'ROOT',Path(folder)),patch.object(pipeline,'OUTPUT',Path(folder)/'public'):
            result=pipeline.generate(RotateDrive(),["villa-altagracia","monsenor"],[],
                {"camps":[{"id":"villa-altagracia","name":"Eco","location":"Villa Altagracia","pdfUrl":"valid"},
                          {"id":"monseñor","name":"Monseñor","location":"Bonao","pdfUrl":"valid"}]},
                "2027-01-02",ficha_available=lambda _:True)
            self.assertEqual(result["campId"],"monsenor")

    def test_heic_originals_are_read_and_prioritized(self):
        class HeicDrive:
            def get(self,url,params,timeout):
                if params.get('q'):
                    root=params['q'].split("'")[1]
                    if root==pipeline.FOLDERS["villa-altagracia"]:
                        return Response([item("E","Fotos","application/vnd.google-apps.folder")])
                    if root=="E":
                        return Response([item("jpeg","000-old.jpg")] + [
                            dict(item("heic"+str(n),f"IMG_{n}.HEIC","image/heic"),
                                 imageMediaMetadata={"time":f"2026:09:0{n+1} 10:00:00"}) for n in range(4)])
                    return Response([])
                ident=url.split('/')[-1].split('?')[0]
                im=source_image(ident)
                data=BytesIO();im.save(data,"HEIF" if ident.startswith("heic") else "JPEG")
                return Response(content=data.getvalue())
        with TemporaryDirectory() as folder,patch.object(pipeline,'ROOT',Path(folder)),patch.object(pipeline,'OUTPUT',Path(folder)/'public'):
            result=pipeline.generate(HeicDrive(),["villa-altagracia"],[],
                  {"camps":[{"id":"villa-altagracia","name":"Eco","location":"Villa Altagracia","pdfUrl":"valid"}]},
                  "2027-01-02",ficha_available=lambda _:True)
            self.assertEqual(result["files"],["heic3","heic2","heic1","heic0"])
            self.assertEqual(len(result["sourcePhotoHashes"]),4)

    def test_scene_labels_are_bound_to_actual_camp_and_source(self):
        label=pipeline.scene_for("villa-altagracia","1TQYbitq9zncJENEmSMCFL9GqQ_4oPvAy")
        self.assertEqual(label["group"],"cabana")
        self.assertIn("cabaña",label["heading"])
        self.assertIsNone(pipeline.scene_for("ocoa","1TQYbitq9zncJENEmSMCFL9GqQ_4oPvAy"))
        self.assertIsNone(pipeline.scene_for("villa-altagracia","unknown"))
        self.assertEqual(pipeline.scene_for("villa-altagracia","1MhqJgB7wGduD49lIvJK3HySogyPoaMEQ")["group"],
                         pipeline.scene_for("villa-altagracia","1QmEMr-FmRvOzDVfWOb7uWGq8_9X8DZtf")["group"])

    def test_full_bleed_middle_and_mint_cta(self):
        photo=Image.new("RGB",(1080,1350),(120,60,40))
        plan=editorial("villa-altagracia","Eco Aldea","Villa Altagracia")
        scene=pipeline.scene_for("villa-altagracia","1sTtVA55s5wZ0kJTys7VJoM2Ba0QXKwzB")
        for index in (2,3,4):
            rendered=render_slide(photo,plan,index,scene if index==2 else None)
            self.assertEqual(rendered.size,(1080,1350))
            self.assertEqual(rendered.getpixel((540,450)),photo.getpixel((540,450)))
            self.assertNotEqual(rendered.getpixel((500,1120)),photo.getpixel((500,1120)))
        self.assertEqual(render_slide(photo,plan,4).getpixel((100,1200)),(199,246,223))

    def test_known_scene_group_never_repeats_and_remote_gate_rejects(self):
        def reviewed(camp,id_):
            groups={"a":"pabellon","b":"pabellon","c":"cabana","d":"bosque","old":"camping"}
            return {"group":groups[id_],"category":"ENTORNO","heading":"Escena verificada","subline":"Foto real."} if id_ in groups else None
        with TemporaryDirectory() as folder,patch.object(pipeline,'ROOT',Path(folder)),patch.object(pipeline,'OUTPUT',Path(folder)/'public'),patch.object(pipeline,'scene_for',side_effect=reviewed):
            result=pipeline.generate(Drive(),["monsenor"],[],
                  {"camps":[{"id":"monseñor","name":"Monseñor","location":"Bonao","pdfUrl":"valid"}]},
                  "2027-01-02",ficha_available=lambda _:True)
            self.assertEqual(result["files"],["a","c","d","old"])
            self.assertEqual(len(set(result["reviewedSceneGroups"].values())),4)
            day=date(2027,1,2)
            result["outputs"]=[f"public/carousels/{day.isoformat()}-monsenor-{n:02}.jpg" for n in range(1,5)]
            claim=proposed_claim(empty_reservation(day),[],day,"carousel","monsenor")
            result["files"]=["a","b","c","d"]
            with self.assertRaisesRegex(RuntimeError,"escenario visual"):
                pipeline.verify_candidate(result,[],day,reservation=claim,allow_without_reel=True,require_reservation=True)

    def test_partial_review_puts_two_known_scenes_in_middle(self):
        def reviewed(camp,id_):
            return {"group":id_,"category":"ENTORNO","heading":"Escena verificada","subline":"Foto real."} if id_ in ("a","b") else None
        with TemporaryDirectory() as folder,patch.object(pipeline,'ROOT',Path(folder)),patch.object(pipeline,'OUTPUT',Path(folder)/'public'),patch.object(pipeline,'scene_for',side_effect=reviewed):
            result=pipeline.generate(Drive(),["monsenor"],[],
                  {"camps":[{"id":"monseñor","name":"Monseñor","location":"Bonao","pdfUrl":"valid"}]},
                  "2027-01-02",ficha_available=lambda _:True)
            self.assertEqual(result["files"][1:3],["a","b"])

    def test_unverified_features_omitted(self):
        p=editorial('bonao','Bonao','Bejuco Aplastado')
        self.assertEqual(p['icons'],())
        self.assertNotIn('restaurante',p['caption'])

    def test_santiago_specific_and_no_price(self):
        p=editorial('santiago','Santiago','Santiago')
        self.assertIn('Presa de Taveras',p['caption'])
        self.assertIn('piscina panorámica',p['caption'])
        self.assertEqual(tuple(label for _,label in p['icons']), ('Camping','Piscina','Glamping'))
        self.assertNotIn('RD$',p['caption'])
        self.assertEqual(len(set(pipeline.PREFERRED_PHOTOS['santiago'])),4)

    def test_santiago_rejects_social_exports_and_prefers_curated_originals(self):
        ids = pipeline.PREFERRED_PHOTOS['santiago']
        class SantiagoDrive:
            def __init__(self): self.read=[]
            def get(self,url,params,timeout):
                if params.get('q'):
                    root=params['q'].split("'")[1]
                    if root == pipeline.FOLDERS['santiago']:
                        return Response([item('S','Fotos','application/vnd.google-apps.folder')])
                    if root == 'S':
                        return Response([item('social','aaa-social.jpg'), item('not-curated','P000001.JPG')]
                            + [item(id_,f'P1050{n}.JPG') for n,id_ in enumerate(reversed(ids))])
                    return Response([])
                id_=url.split('/')[-1].split('?')[0]
                self.read.append(id_)
                data=BytesIO()
                im=source_image(id_,(1800,2200))
                im.getexif()[271]='Panasonic'; im.getexif()[272]='DMC-G7'
                im.save(data,'JPEG',exif=im.getexif())
                return Response(content=data.getvalue())
        drive=SantiagoDrive()
        with TemporaryDirectory() as folder, patch.object(pipeline,'ROOT',Path(folder)), patch.object(pipeline,'OUTPUT',Path(folder)/'public'):
            result=pipeline.generate(drive,['santiago'],[],
                {'camps':[{'id':'santiago','name':'Santiago','location':'Santiago','pdfUrl':'verified'}]},
                '2026-12-21',ficha_available=lambda url: True)
            self.assertEqual(result['files'],list(ids))
            self.assertEqual(drive.read,list(ids))

    def test_valle_uses_specific_sourced_details(self):
        p=editorial('el-valle','El Valle, Samana','El Valle, Samana')
        self.assertEqual(p['name'], 'Playa El Valle')
        self.assertEqual(tuple(label for _,label in p['icons']), ('Camping', 'Baños', 'Restaurante'))
        self.assertIn('restaurante con costo adicional',p['caption'])
        self.assertIn('tarifa final',p['caption'])
        self.assertNotIn('RD$',p['caption'])

    def test_ocoa_uses_specific_sourced_details(self):
        p=editorial('ocoa','Ocoa','Rancho Arriba')
        self.assertEqual(tuple(label for _,label in p['icons']), ('Baños', 'Fogón', 'Río'))
        self.assertTrue(all(icon_id is None for icon_id,_ in p['icons']))
        self.assertIn('Lleva tus alimentos',p['caption'])
        self.assertNotIn('RD$',p['caption'])

if __name__=='__main__': unittest.main()

