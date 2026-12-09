"""Essais d'intégration sur une base temporaire et des comptes synthétiques.

Lancer depuis le dossier du projet :  python3 -m unittest discover -s tests -v
Aucune donnée réelle : patients et comptes sont créés pour l'essai puis effacés.
"""
import datetime, http.client, json, os, secrets, sys, tempfile, threading, unittest
from pathlib import Path

TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ['CLINIC_DB'] = str(Path(TMP.name) / 'essai.sqlite3')
os.environ['CLINIC_ERROR_LOG'] = str(Path(TMP.name) / 'erreurs.log')
os.environ['CLINIC_BACKUP_DIR'] = str(Path(TMP.name) / 'sauvegardes')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

PASSWORD = secrets.token_urlsafe(18)


class Client:
    def __init__(self, port):
        self.port, self.cookie, self.csrf = port, '', ''

    def call(self, method, path, data=None, origin=True, csrf=True):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        h = {'Content-Type': 'application/json', 'Host': f'127.0.0.1:{self.port}'}
        if self.cookie: h['Cookie'] = self.cookie
        if origin: h['Origin'] = f'http://127.0.0.1:{self.port}'
        if csrf and self.csrf: h['X-CSRF-Token'] = self.csrf
        c.request(method, path, json.dumps(data) if data is not None else None, h)
        r = c.getresponse(); raw = r.read().decode()
        sc = r.getheader('Set-Cookie')
        if sc and sc.startswith('clinic_session='): self.cookie = sc.split(';')[0]
        try: body = json.loads(raw)
        except ValueError: body = raw
        c.close(); return r.status, body

    def login(self, user):
        st, b = self.call('POST', '/api/login', {'username': user, 'password': PASSWORD})
        assert st == 200, b
        self.csrf = b['csrf']; return self


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.init()
        for user, role in [('admin1', 'admin'), ('accueil1', 'reception'), ('infirmier1', 'nurse'), ('caisse1', 'cashier'),
                           ('tech1', 'lab_technician'), ('bio1', 'lab_verifier')]:
            app.create_user(user, role, PASSWORD, {'bio1': 'Biologiste Essai'}.get(user, ''))
        cls.srv = app.ThreadingHTTPServer(('127.0.0.1', 0), app.H); cls.srv.is_tls = False
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); TMP.cleanup()

    def client(self, user): return Client(self.port).login(user)

    def new_patient(self, who='infirmier1', **extra):
        data = {'first_name': 'Essai', 'last_name': 'Fictif' + secrets.token_hex(3), 'sex': 'F', 'birth_date': '1995-01-15', **extra}
        st, b = self.client(who).call('POST', '/api/patients', data)
        self.assertEqual(st, 201, b); return b['id']

    def validated_order(self, pid, panels, results):
        nurse = self.client('infirmier1')
        oid = nurse.call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': panels})[1]['id']
        st, b = self.client('tech1').call('POST', '/api/lab-orders/results', {'id': oid, 'sample_date': '2026-12-09', 'results': results})
        self.assertEqual(st, 200, b)
        st, b = self.client('bio1').call('POST', '/api/lab-orders/validate', {'id': oid})
        self.assertEqual(st, 200, b); return oid, b

    def test_securite_de_base(self):
        anon = Client(self.port)
        self.assertEqual(anon.call('GET', '/api/patients')[0], 401)
        self.assertEqual(anon.call('GET', '/print/lab/x')[0], 401)
        nurse = self.client('infirmier1')
        self.assertEqual(nurse.call('POST', '/api/patients', {'first_name': 'A', 'last_name': 'B'}, csrf=False)[0], 403)
        self.assertEqual(nurse.call('POST', '/api/patients', {'first_name': 'A', 'last_name': 'B'}, origin=False)[0], 403)
        self.assertEqual(Client(self.port).call('GET', '/._app.js')[0], 404)
        # Hors mode essai : pas de liste de comptes, et « demo » ne dispense jamais du mot de passe
        self.assertEqual(anon.call('GET', '/api/demo')[1], {'demo': False})
        self.assertEqual(anon.call('POST', '/api/login', {'username': 'infirmier1', 'demo': True})[0], 401)
        self.assertEqual(self.client('caisse1').call('POST', '/api/patients', {'first_name': 'A', 'last_name': 'B'})[0], 403)

    def test_fiche_consultation(self):
        pid = self.new_patient(); nurse = self.client('infirmier1')
        nurse.call('POST', '/api/visits', {'patient_id': pid, 'reason': 'Essai'})
        st, b = nurse.call('POST', '/api/consultations', {'patient_id': pid, 'data': {
            'motifs': 'Fièvre fictive', 'poids': '58', 'taille': '1,70', 'ta_sys': '110', 'ta_dia': '70', 'age': '31', 'tdr_palu': 'Positif'},
            'patient': {'profession': 'Essai', 'social_protection': 'CMU'}})
        self.assertEqual(st, 201, b)
        st, d = nurse.call('GET', '/api/patient/' + pid)
        c = d['consultations'][0]['data']
        self.assertEqual(c['imc'], '20.1'); self.assertEqual(c['tranche_age'], '25-49 ans')
        self.assertEqual(d['patient']['social_protection'], 'CMU')
        self.assertIsNotNone(d['consultations'][0]['visit_id'])
        # Valeurs refusées
        self.assertEqual(nurse.call('POST', '/api/consultations', {'patient_id': pid, 'data': {'champ_inconnu': 'x'}})[0], 400)
        self.assertEqual(nurse.call('POST', '/api/consultations', {'patient_id': pid, 'data': {'temperature': '80'}})[0], 400)
        self.assertEqual(nurse.call('POST', '/api/consultations', {'patient_id': pid, 'data': {'tdr_palu': 'Peut-être'}})[0], 400)
        # La caisse et le labo ne voient pas les fiches de consultation
        self.assertEqual(self.client('caisse1').call('GET', '/api/patient/' + pid)[1]['consultations'], [])
        self.assertEqual(self.client('tech1').call('GET', '/api/patient/' + pid)[1]['consultations'], [])
        self.assertEqual(self.client('caisse1').call('POST', '/api/consultations', {'patient_id': pid, 'data': {'motifs': 'x'}})[0], 403)

    def test_parcours_laboratoire(self):
        pid = self.new_patient(); nurse = self.client('infirmier1'); tech = self.client('tech1'); bio = self.client('bio1')
        st, b = nurse.call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['NFS', 'PARASITO_IMMUNO'], 'prescriber': 'IDE Essai', 'clinical_info': 'fièvre'})
        self.assertEqual(st, 201, b); oid = b['id']
        self.assertEqual(nurse.call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['INCONNU']})[0], 400)
        self.assertEqual(self.client('accueil1').call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['NFS']})[0], 403)
        # Liste de travail
        st, wl = tech.call('GET', '/api/lab-orders?status=Demand%C3%A9e')
        self.assertIn(oid, [o['id'] for o in wl])
        self.assertEqual(nurse.call('GET', '/api/lab-orders')[0], 403)
        # Saisie : contrôles
        self.assertEqual(tech.call('POST', '/api/lab-orders/results', {'id': oid, 'results': {'BIOCHIMIE.glycemie': '1'}})[0], 400)
        self.assertEqual(tech.call('POST', '/api/lab-orders/results', {'id': oid, 'results': {'NFS.wbc': 'beaucoup'}})[0], 400)
        self.assertEqual(tech.call('POST', '/api/lab-orders/results', {'id': oid, 'results': {'PARASITO_IMMUNO.ge': 'Peut-être'}})[0], 400)
        st, b = tech.call('POST', '/api/lab-orders/results', {'id': oid, 'sample_date': '2026-12-09',
                          'results': {'NFS.wbc': '12,4', 'NFS.hgb': '13.6', 'NFS.plt': '90', 'PARASITO_IMMUNO.ge': 'Positive', 'PARASITO_IMMUNO.densite': '120'}})
        self.assertEqual(st, 200, b)
        # Avant validation, l'infirmier ne voit ni les valeurs ni la fiche imprimable
        d = nurse.call('GET', '/api/patient/' + pid)[1]['lab_orders'][0]
        self.assertEqual(d['status'], 'Saisie'); self.assertEqual(d['results'], {})
        self.assertEqual(nurse.call('GET', '/print/lab/' + oid)[0], 403)
        # Le technicien ne peut pas valider; la même personne ne peut pas saisir et valider
        self.assertEqual(tech.call('POST', '/api/lab-orders/validate', {'id': oid})[0], 403)
        bio.call('POST', '/api/lab-orders/results', {'id': oid, 'sample_date': '2026-12-09', 'results': {'NFS.wbc': '12,4'}})
        self.assertEqual(bio.call('POST', '/api/lab-orders/validate', {'id': oid})[0], 403)
        tech.call('POST', '/api/lab-orders/results', {'id': oid, 'sample_date': '2026-12-09',
                  'results': {'NFS.wbc': '12,4', 'NFS.hgb': '13.6', 'NFS.plt': '90', 'PARASITO_IMMUNO.ge': 'Positive', 'PARASITO_IMMUNO.densite': '120'}})
        st, b = bio.call('POST', '/api/lab-orders/validate', {'id': oid})
        self.assertEqual(st, 200, b)
        # Après validation : plus de modification, résultats visibles avec signalement des valeurs hors normes
        self.assertEqual(tech.call('POST', '/api/lab-orders/results', {'id': oid, 'results': {}})[0], 409)
        d = nurse.call('GET', '/api/patient/' + pid)[1]['lab_orders'][0]
        self.assertEqual(d['status'], 'Validée'); self.assertEqual(d['flags']['NFS.wbc'], 'H'); self.assertEqual(d['flags']['NFS.plt'], 'B')
        self.assertEqual(d['flags']['NFS.hgb'], '')
        st, page = nurse.call('GET', '/print/lab/' + oid)
        self.assertEqual(st, 200)
        self.assertIn('HÉMOBIOLOGIE', page); self.assertIn('Validé par Biologiste Essai', page); self.assertNotIn('PROVISOIRE', page)
        self.assertIn('12,4 ↑', page); self.assertIn('logo.jpg', page)

    def test_echappement_fiche_imprimee(self):
        pid = self.new_patient(); nurse = self.client('infirmier1')
        oid = nurse.call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['BPN'], 'prescriber': '<script>alert(1)</script>'})[1]['id']
        st, page = self.client('tech1').call('GET', '/print/lab/' + oid)
        self.assertEqual(st, 200); self.assertNotIn('<script>alert', page); self.assertIn('PROVISOIRE', page)

    def test_cloture_visite(self):
        pid = self.new_patient(); nurse = self.client('infirmier1')
        vid = nurse.call('POST', '/api/visits', {'patient_id': pid})[1]['id']
        self.assertEqual(nurse.call('POST', '/api/visits/close', {'visit_id': vid})[0], 200)
        self.assertEqual(nurse.call('POST', '/api/visits/close', {'visit_id': vid})[0], 404)


    def test_doublons_et_modification(self):
        nurse = self.client('accueil1')
        data = {'first_name': 'Doublon', 'last_name': 'Essai' + secrets.token_hex(3), 'sex': 'M', 'birth_date': '1980-02-02'}
        st, b = nurse.call('POST', '/api/patients', data); self.assertEqual(st, 201, b); pid = b['id']
        st, b = nurse.call('POST', '/api/patients', data)
        self.assertEqual(st, 409); self.assertEqual(b['duplicates'][0]['id'], pid)
        self.assertEqual(nurse.call('POST', '/api/patients', {**data, 'confirm_duplicate': True})[0], 201)
        self.assertEqual(nurse.call('POST', '/api/patients/update', {'patient_id': pid, 'phone': '01 02 03 04 05'})[0], 200)
        found = nurse.call('GET', '/api/patients?q=01%2002%2003')[1]
        self.assertIn(pid, [x['id'] for x in found])
        self.assertEqual(self.client('caisse1').call('POST', '/api/patients/update', {'patient_id': pid, 'phone': '1'})[0], 403)

    def test_allergies_et_ordonnance(self):
        pid = self.new_patient(); nurse = self.client('infirmier1')
        self.assertEqual(nurse.call('POST', '/api/allergies', {'patient_id': pid, 'none': True})[0], 201)
        self.assertEqual(nurse.call('GET', '/api/patient/' + pid)[1]['patient']['nka'], 1)
        self.assertEqual(nurse.call('POST', '/api/allergies', {'patient_id': pid, 'substance': 'Pénicillines', 'reaction': 'Urticaire', 'severity': 'Sévère (anaphylaxie)'})[0], 201)
        d = nurse.call('GET', '/api/patient/' + pid)[1]
        self.assertEqual(d['patient']['nka'], 0); self.assertEqual(d['allergies'][0]['substance'], 'Pénicillines')
        self.assertEqual(nurse.call('POST', '/api/allergies', {'patient_id': pid, 'none': True})[0], 409)
        # Tout le personnel voit les allergies, même la caisse
        self.assertEqual(len(self.client('caisse1').call('GET', '/api/patient/' + pid)[1]['allergies']), 1)
        rx = {'patient_id': pid, 'items': [{'drug': 'Amoxicilline 500 mg gélule', 'dosage': '1 gél × 3/jour', 'duration': '7 jours'}]}
        st, b = nurse.call('POST', '/api/prescriptions', rx)
        self.assertEqual(st, 409); self.assertEqual(b['conflicts'][0]['allergies'], ['Pénicillines'])
        st, b = nurse.call('POST', '/api/prescriptions', {**rx, 'override_reason': 'Essai : allergie contestée'})
        self.assertEqual(st, 201, b); rid = b['id']
        st, b = nurse.call('POST', '/api/prescriptions', {'patient_id': pid, 'items': [{'drug': 'Paracétamol 500 mg comprimé', 'dosage': ''}]})
        self.assertEqual(st, 400)
        st, page = nurse.call('GET', '/print/prescription/' + rid)
        self.assertEqual(st, 200); self.assertIn('Amoxicilline', page); self.assertIn('Pénicillines', page)
        self.assertEqual(self.client('caisse1').call('GET', '/print/prescription/' + rid)[0], 403)
        self.assertEqual(self.client('caisse1').call('POST', '/api/prescriptions', rx)[0], 403)
        audit = [r['action'] for r in self.client('admin1').call('GET', '/api/admin/audit?q=outrepassee')[1]]
        self.assertIn('alerte_allergie_outrepassee', audit)
        aid = d['allergies'][0]['id']
        self.assertEqual(nurse.call('POST', '/api/allergies/remove', {'id': aid})[0], 200)
        self.assertEqual(nurse.call('GET', '/api/patient/' + pid)[1]['allergies'], [])

    def test_valeur_critique_rectification_anteriorite(self):
        pid = self.new_patient(); nurse = self.client('infirmier1'); bio = self.client('bio1')
        first, _ = self.validated_order(pid, ['NFS'], {'NFS.hgb': '11.0'})
        oid, b = self.validated_order(pid, ['NFS'], {'NFS.hgb': '5.8', 'NFS.wbc': '6'})
        self.assertTrue(b['critical'])
        d = nurse.call('GET', '/api/patient/' + pid)[1]
        self.assertEqual(d['alerts'][0]['level'], 'high'); self.assertEqual(d['alerts'][0]['order_id'], oid)
        o = self.client('tech1').call('GET', '/api/lab-orders/' + oid)[1]
        self.assertEqual(o['previous']['hgb']['value'], '11.0'); self.assertEqual(o['critical_keys'], ['NFS.hgb'])
        page = nurse.call('GET', '/print/lab/' + oid)[1]
        self.assertIn('5,8 !!', page); self.assertIn('11,0', page)
        # Prise en compte par l'équipe soignante
        self.assertEqual(self.client('tech1').call('POST', '/api/lab-orders/ack', {'id': oid})[0], 403)
        self.assertEqual(nurse.call('POST', '/api/lab-orders/ack', {'id': oid, 'note': 'Médecin prévenu'})[0], 200)
        self.assertEqual(nurse.call('POST', '/api/lab-orders/ack', {'id': oid})[0], 409)
        self.assertFalse(any(a.get('order_id') for a in nurse.call('GET', '/api/patient/' + pid)[1]['alerts']))
        # Rectification : motif obligatoire, ancienne valeur conservée, prise en compte remise à zéro
        self.assertEqual(self.client('tech1').call('POST', '/api/lab-orders/amend', {'id': oid, 'results': {'NFS.hgb': '6.8'}, 'reason': 'x'})[0], 403)
        self.assertEqual(bio.call('POST', '/api/lab-orders/amend', {'id': oid, 'results': {'NFS.hgb': '6.8'}})[0], 400)
        self.assertEqual(bio.call('POST', '/api/lab-orders/amend', {'id': oid, 'results': {'NFS.hgb': '6.8', 'NFS.wbc': '6'}, 'reason': 'Erreur de transcription'})[0], 200)
        o = self.client('tech1').call('GET', '/api/lab-orders/' + oid)[1]
        self.assertEqual(o['results']['NFS.hgb'], '6.8'); self.assertEqual(o['history'][0]['previous']['NFS.hgb'], '5.8')
        self.assertIsNone(o['critical_ack_at'])
        self.assertIn('rectifié', nurse.call('GET', '/print/lab/' + oid)[1])
        self.assertEqual(bio.call('POST', '/api/lab-orders/amend', {'id': first, 'results': {'BIOCHIMIE.glycemie': '1'}, 'reason': 'x'})[0], 400)

    def test_annulation_et_urgence(self):
        pid = self.new_patient(); nurse = self.client('infirmier1'); tech = self.client('tech1')
        st, b = nurse.call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['BIOCHIMIE'], 'priority': 'Urgent'})
        self.assertEqual(st, 201); oid = b['id']
        self.assertEqual(nurse.call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['NFS'], 'priority': 'Tout de suite'})[0], 400)
        wl = tech.call('GET', '/api/lab-orders?status=Demand%C3%A9e')[1]
        self.assertEqual(wl[0]['priority'], 'Urgent')
        self.assertEqual(nurse.call('POST', '/api/lab-orders/cancel', {'id': oid})[0], 400)
        self.assertEqual(nurse.call('POST', '/api/lab-orders/cancel', {'id': oid, 'reason': 'Prescrit par erreur'})[0], 200)
        self.assertEqual(tech.call('POST', '/api/lab-orders/results', {'id': oid, 'results': {'BIOCHIMIE.glycemie': '1'}})[0], 409)
        self.assertIn('DEMANDE ANNULÉE', tech.call('GET', '/print/lab/' + oid)[1])

    def test_caisse(self):
        pid = self.new_patient(social_protection='CMU'); nurse = self.client('infirmier1'); cash = self.client('caisse1')
        nurse.call('POST', '/api/visits', {'patient_id': pid, 'reason': 'Essai'})
        nurse.call('POST', '/api/consultations', {'patient_id': pid, 'data': {'motifs': 'Essai', 'type_visite': 'Consultant'}})
        nurse.call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['NFS']})
        self.assertEqual(nurse.call('GET', '/api/billing/patient/' + pid)[0], 403)
        b = cash.call('GET', '/api/billing/patient/' + pid)[1]
        self.assertEqual([x['code'] for x in b['lines']], ['CONSULTATION', 'LAB_NFS'])
        self.assertEqual(b['coverage'], {'label': 'CMU', 'pct': 70})
        self.assertIn(pid, [x['patient']['id'] for x in cash.call('GET', '/api/billing/queue')[1]])
        wl = self.client('tech1').call('GET', '/api/lab-orders?status=Demand%C3%A9e')[1]
        self.assertEqual(next(o for o in wl if o['patient_id'] == pid)['payment'], 'Non facturé')
        st, inv = cash.call('POST', '/api/invoices', {'patient_id': pid, 'sources': [x['source'] for x in b['lines']],
                            'extra': [{'label': 'Pansement simple', 'price': 500, 'qty': 2}], 'coverage_label': 'CMU', 'coverage_pct': 70})
        self.assertEqual(st, 201, inv)
        self.assertEqual(inv['patient_share'], 6000 - 4200)  # (2000 + 3000 + 1000) × 30 %
        # Une même ligne ne peut pas être facturée deux fois
        self.assertEqual(cash.call('POST', '/api/invoices', {'patient_id': pid, 'sources': [b['lines'][0]['source']]})[0], 409)
        self.assertEqual(cash.call('POST', '/api/invoices/pay', {'invoice_id': inv['id'], 'amount': 5000, 'method': 'Espèces'})[0], 400)
        self.assertEqual(cash.call('POST', '/api/invoices/pay', {'invoice_id': inv['id'], 'amount': 800, 'method': 'Bitcoin'})[0], 400)
        st, r = cash.call('POST', '/api/invoices/pay', {'invoice_id': inv['id'], 'amount': 800, 'method': 'Wave', 'reference': 'ESSAI-1'})
        self.assertEqual((st, r['remaining']), (200, 1000))
        self.assertEqual(cash.call('POST', '/api/invoices/cancel', {'invoice_id': inv['id'], 'reason': 'x'})[0], 409)
        cash.call('POST', '/api/invoices/pay', {'invoice_id': inv['id'], 'amount': 1000, 'method': 'Espèces'})
        self.assertEqual(cash.call('POST', '/api/invoices/pay', {'invoice_id': inv['id'], 'amount': 1, 'method': 'Espèces'})[0], 409)
        wl = self.client('tech1').call('GET', '/api/lab-orders?status=Demand%C3%A9e')[1]
        self.assertEqual(next(o for o in wl if o['patient_id'] == pid)['payment'], 'Payé')
        st, page = cash.call('GET', '/print/invoice/' + inv['id'])
        self.assertEqual(st, 200); self.assertIn('PAYÉ', page); self.assertIn('mille-huit-cents', page)
        j = cash.call('GET', '/api/cash-journal')[1]
        self.assertGreaterEqual(j['by_method'].get('Wave', 0), 800)
        self.assertEqual(cash.call('GET', '/api/cash-journal?date=hier')[0], 400)
        # Annulation d'une facture non payée : les actes redeviennent facturables
        nurse.call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['BPN']})
        src = cash.call('GET', '/api/billing/patient/' + pid)[1]['lines'][0]['source']
        inv2 = cash.call('POST', '/api/invoices', {'patient_id': pid, 'sources': [src]})[1]
        self.assertEqual(cash.call('POST', '/api/invoices/cancel', {'invoice_id': inv2['id']})[0], 400)
        self.assertEqual(cash.call('POST', '/api/invoices/cancel', {'invoice_id': inv2['id'], 'reason': 'Erreur'})[0], 200)
        self.assertEqual(cash.call('GET', '/api/billing/patient/' + pid)[1]['lines'][0]['source'], src)

    def test_securite_ordonnance(self):
        nurse = self.client('infirmier1')
        # Nom commercial : « Augmentin » doit déclencher l'alerte pénicillines
        adult = self.new_patient()
        nurse.call('POST', '/api/allergies', {'patient_id': adult, 'substance': 'Pénicillines'})
        st, b = nurse.call('POST', '/api/prescriptions', {'patient_id': adult, 'items': [{'drug': 'Augmentin 1 g', 'dosage': '1 cp × 2/jour'}]})
        self.assertEqual(st, 409); self.assertEqual(b['conflicts'][0]['allergies'], ['Pénicillines'])
        # Enfant de 3 ans : poids obligatoire, surdosage bloquant, conseil de dose en direct
        child = self.new_patient(birth_date=(datetime.date.today() - datetime.timedelta(days=3 * 365 + 30)).isoformat())
        rx = {'patient_id': child, 'items': [{'drug': 'Paracétamol 500 mg cp', 'dosage': '1 cp × 4/jour'}]}
        st, b = nurse.call('POST', '/api/prescriptions', rx)
        self.assertEqual(st, 409); self.assertIn('Poids obligatoire', b['alerts'][0]['text'])
        st, b = nurse.call('POST', '/api/prescriptions', {**rx, 'weight': '12'})
        self.assertEqual(st, 409); self.assertTrue(any('Surdosage' in a['text'] for a in b['alerts']))
        st, b = nurse.call('POST', '/api/prescriptions/check', {'patient_id': child, 'weight': '12', 'items': [{'drug': 'Paracétamol sirop 120 mg/5 ml', 'dosage': '7,5 ml × 4/jour'}]})
        self.assertEqual(st, 200); self.assertFalse(b['blocking']); self.assertIn('7,5 ml', b['hints']['0'])
        st, b = nurse.call('POST', '/api/prescriptions', {'patient_id': child, 'weight': '12', 'items': [{'drug': 'Paracétamol sirop 120 mg/5 ml', 'dosage': '7,5 ml × 4/jour'}]})
        self.assertEqual(st, 201, b)
        st, b = nurse.call('POST', '/api/prescriptions', {**rx, 'weight': '12', 'override_reason': 'Essai de motif'})
        self.assertEqual(st, 201, b)
        audit = [r['action'] for r in self.client('admin1').call('GET', '/api/admin/audit?q=dose')[1]]
        self.assertIn('alerte_dose_outrepassee', audit)
        self.assertEqual(nurse.call('POST', '/api/prescriptions', {**rx, 'weight': '9999'})[0], 400)
        self.assertEqual(self.client('caisse1').call('POST', '/api/prescriptions/check', rx)[0], 403)

    def test_contacter_le_patient(self):
        pid = self.new_patient(phone='00 00 00 00 09', email='essai@example.com', contact_pref='WhatsApp')
        msg = {'patient_id': pid, 'channel': 'WhatsApp', 'template': 'resultats'}
        self.assertEqual(self.client('accueil1').call('POST', '/api/patients/contact', msg)[0], 201)
        self.assertEqual(self.client('caisse1').call('POST', '/api/patients/contact', {**msg, 'channel': 'SMS', 'template': 'paiement'})[0], 201)
        self.assertEqual(self.client('tech1').call('POST', '/api/patients/contact', msg)[0], 403)
        self.assertEqual(self.client('accueil1').call('POST', '/api/patients/contact', {**msg, 'channel': 'Pigeon'})[0], 400)
        audit = [r['action'] for r in self.client('admin1').call('GET', '/api/admin/audit?q=contact')[1]]
        self.assertIn('contact_patient:WhatsApp:resultats', audit)
        self.assertEqual(self.client('accueil1').call('POST', '/api/patients', {'first_name': 'A', 'last_name': 'B', 'email': 'pas-une-adresse'})[0], 400)
        refus = self.new_patient(phone='00 00 00 00 08', contact_pref="Refuse d'être contacté")
        self.assertEqual(self.client('accueil1').call('POST', '/api/patients/contact', {**msg, 'patient_id': refus})[0], 409)
        tpl = self.client('accueil1').call('GET', '/api/referentiel')[1]['message_templates']
        self.assertNotIn('{', tpl['resultats']['text'].replace('{prenom}', '').replace('{clinique}', ''))

    def test_tableau_par_gravite(self):
        nurse = self.client('infirmier1')
        calm, sick = self.new_patient(), self.new_patient()
        nurse.call('POST', '/api/visits', {'patient_id': calm, 'reason': 'Contrôle'})
        nurse.call('POST', '/api/visits', {'patient_id': sick, 'reason': 'Fièvre'})
        nurse.call('POST', '/api/consultations', {'patient_id': sick, 'data': {'temperature': '40.5', 'motifs': 'Essai'}})
        rows = nurse.call('GET', '/api/board')[1]
        ids = [r['patient_id'] for r in rows]
        self.assertLess(ids.index(sick), ids.index(calm))
        self.assertEqual(next(r for r in rows if r['patient_id'] == sick)['triage']['level'], 'Urgent')
        front = next(r for r in self.client('caisse1').call('GET', '/api/board')[1] if r['patient_id'] == sick)
        self.assertEqual(front['triage']['level'], 'Urgent'); self.assertNotIn('alerts', front)

    def test_tableau_du_jour(self):
        pid = self.new_patient(); nurse = self.client('infirmier1')
        nurse.call('POST', '/api/visits', {'patient_id': pid, 'reason': 'Essai tableau'})
        nurse.call('POST', '/api/allergies', {'patient_id': pid, 'substance': 'Sulfamides'})
        row = lambda who: next(x for x in self.client(who).call('GET', '/api/board')[1] if x['patient_id'] == pid)
        self.assertEqual(row('infirmier1')['step'], 'En attente')
        nurse.call('POST', '/api/consultations', {'patient_id': pid, 'data': {'temperature': '40.2', 'motifs': 'Essai'}})
        r = row('infirmier1')
        self.assertEqual(r['step'], 'Consultation faite'); self.assertEqual(r['allergies'], ['Sulfamides'])
        self.assertTrue(any(a['level'] == 'high' for a in r['alerts']))
        r = row('caisse1')
        self.assertNotIn('alerts', r); self.assertEqual(r['to_bill'], 2000)
        nurse.call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['NFS']})
        self.assertEqual(row('infirmier1')['step'], 'Au laboratoire')
        self.assertEqual(self.client('tech1').call('GET', '/api/board')[0], 403)

    def test_administration(self):
        admin = self.client('admin1'); name = 'essai.' + secrets.token_hex(3)
        self.assertEqual(self.client('infirmier1').call('GET', '/api/admin/users')[0], 403)
        self.assertEqual(admin.call('POST', '/api/admin/users', {'username': name, 'role': 'nurse', 'password': 'court'})[0], 400)
        st, b = admin.call('POST', '/api/admin/users', {'username': name, 'role': 'nurse', 'password': PASSWORD, 'full_name': 'IDE Essai'})
        self.assertEqual(st, 201, b); uid = b['id']
        self.assertEqual(admin.call('POST', '/api/admin/users', {'username': name, 'role': 'nurse', 'password': PASSWORD})[0], 400)
        other = self.client(name)
        self.assertEqual(other.call('GET', '/api/me')[1]['full_name'], 'IDE Essai')
        me = next(u for u in admin.call('GET', '/api/admin/users')[1] if u['username'] == 'admin1')
        self.assertEqual(admin.call('POST', '/api/admin/users/update', {'id': me['id'], 'active': False})[0], 403)
        self.assertEqual(admin.call('POST', '/api/admin/users/update', {'id': me['id'], 'role': 'nurse'})[0], 403)
        # Désactivation : la session en cours est coupée et la connexion refusée
        self.assertEqual(admin.call('POST', '/api/admin/users/update', {'id': uid, 'active': False})[0], 200)
        self.assertEqual(other.call('GET', '/api/patients')[0], 401)
        self.assertEqual(Client(self.port).call('POST', '/api/login', {'username': name, 'password': PASSWORD})[0], 401)
        # Paramètres : coordonnées imprimées, tarifs, CMU
        st, _ = admin.call('POST', '/api/admin/settings', {'clinic': {'address': 'Adresse <b>fictive</b>', 'phone': '00 00 00 00'}, 'cmu_pct': 80,
                           'tarifs': [{'code': 'CONSULTATION', 'label': 'Consultation', 'price': 2500}, {'label': 'Pansement', 'price': 1000}]})
        self.assertEqual(st, 200)
        s = admin.call('GET', '/api/admin/settings')[1]
        self.assertEqual(s['cmu_pct'], 80); self.assertFalse(s['tarifs_indicatifs'])
        self.assertTrue(any(t['label'] == 'Pansement' and not t['builtin'] for t in s['tarifs']))
        self.assertEqual(admin.call('POST', '/api/admin/settings', {'cmu_pct': 150})[0], 400)
        pid = self.new_patient(); oid = self.client('infirmier1').call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['BPN']})[1]['id']
        page = self.client('tech1').call('GET', '/print/lab/' + oid)[1]
        self.assertIn('Adresse &lt;b&gt;fictive&lt;/b&gt;', page)
        admin.call('POST', '/api/admin/settings', {'cmu_pct': 70, 'tarifs': [{'code': k, 'label': v[0], 'price': v[1]} for k, v in app.ref.TARIFS.items()]})

    def test_sauvegarde(self):
        admin = self.client('admin1')
        app.BACKUP_DIR = Path(TMP.name) / 'sauvegardes'
        self.assertEqual(self.client('infirmier1').call('POST', '/api/admin/backups', {})[0], 403)
        st, b = admin.call('POST', '/api/admin/backups', {})
        self.assertEqual(st, 201, b)
        files = admin.call('GET', '/api/admin/backups')[1]['files']
        self.assertEqual(files[0]['name'], b['name'])
        self.assertEqual(app.sauvegarde.verify(app.BACKUP_DIR / b['name']), 'ok')
        if os.name != 'nt':  # Windows protège par ACL, pas par bits POSIX
            self.assertEqual(oct((app.BACKUP_DIR / b['name']).stat().st_mode & 0o777), '0o600')

    def test_robustesse(self):
        # Santé et méthodes non prévues
        anon = Client(self.port)
        st, b = anon.call('GET', '/api/health'); self.assertEqual(st, 200); self.assertTrue(b['ok'])
        self.assertEqual(anon.call('DELETE', '/api/patients')[0], 405)
        # Deux postes saisissent la même demande : le second doit recharger
        pid = self.new_patient(); tech = self.client('tech1')
        oid = self.client('infirmier1').call('POST', '/api/lab-orders', {'patient_id': pid, 'panels': ['NFS']})[1]['id']
        first = {'id': oid, 'sample_date': '2026-12-09', 'results': {'NFS.wbc': '12'}, 'base': ''}
        self.assertEqual(tech.call('POST', '/api/lab-orders/results', first)[0], 200)
        st, b = tech.call('POST', '/api/lab-orders/results', {**first, 'results': {'NFS.wbc': '13'}})
        self.assertEqual(st, 409, b)
        st, o = tech.call('GET', f'/api/lab-orders/{oid}')
        self.assertEqual(o['order']['results']['NFS.wbc'] if 'order' in o else o['results']['NFS.wbc'], '12')
        # Session fermée après inactivité côté serveur
        idle = self.client('infirmier1')
        with app.db() as c: c.execute("UPDATE sessions SET last_seen='2000-01-01T00:00:00+00:00', created_at='2000-01-01T00:00:00+00:00'")
        self.assertEqual(idle.call('GET', '/api/patients')[0], 401)
        # Corps de requête invalide
        self.assertEqual(self.client('infirmier1').call('POST', '/api/patients', ['liste'])[0], 400)

if __name__ == '__main__':
    unittest.main()
