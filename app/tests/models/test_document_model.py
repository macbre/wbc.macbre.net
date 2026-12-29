# -*- coding: utf-8 -*-
import unittest
from unittest.mock import patch

from wbc import app
from wbc.models import DocumentModel

from ..helpers import get_sphinx_mock


class DocumentModelTest(unittest.TestCase):
    def setUp(self):
        chapter = u'POWSTANIE WIELKOPOLSKIE NA POCZTÓWKACH, PLAKATACH, DYPLOMACH I ULOTKACH (DO 1921 R.)'

        self.model = DocumentModel(**{
            'id': 6224,
            'issue_id': 123,
            'read_time': 116,
            'chapter': chapter,
            'content': chapter + 'foo\n\n\n\n<bar>'
        })

    def test_accessor(self):
        assert self.model['id'] == 6224
        assert self.model['chapter'] == \
            u'POWSTANIE WIELKOPOLSKIE NA POCZTÓWKACH, PLAKATACH, DYPLOMACH I ULOTKACH (DO 1921 R.)'

    def test_urls(self):
        with app.test_request_context():
            assert self.model.get_full_url() == \
                '/document/6224/powstanie-wielkopolskie-na-pocztowkach-plakatach-dyplomach-i-ulotkach-do-1921-r.html'

            assert self.model.get_djvu_url() == \
                'http://www.wbc.poznan.pl/dlibra/doccontent?id=123'

            assert self.model.get_json_url() == \
                '/api/v1/documents/6224'

            assert self.model.get_txt_url() == \
                '/api/v1/documents/6224.txt'

    def test_long_urls(self):
        with app.test_request_context():
            model = DocumentModel(**{
                'id': 6224,
                'issue_id': 123,
                'chapter': u'foobar' * 1024,
            })

            assert model.get_full_url() == \
                '/document/6224/foobarfoobarfoobarfoobarfoobarfoobarfoobarfoobarfoobarfoobarfoobarfoobarfoobarfoobarfoobarfoobarfoob.html'

    def test_get_read_time(self):
        assert self.model.get_read_time() == 116

    def test_get_content(self):
        assert self.model._get_content() == 'foo\n\n\n\n<bar>'

    def test_get_html_content(self):
        assert self.model.get_html_content() == '<p>foo</p>\n\n<p>&lt;bar&gt;</p>'

    def test_ocr_art_between_text_and_caption(self):
        noise = ",.....\n.....,.\n\n><h , '  '. t; ra .',..' ' .  'fi.. 11.;;' ,,,,,;\n;;\n"
        caption = 'Ryc. 1. Łódź & Poznań.'
        raw = 'Rozdział\nTekst.\n' + noise + caption
        model = DocumentModel(id=5978, chapter='Rozdział', content=raw, read_time=10,
                              issue_id=1, issue_name='Kronika', published_year=2001)

        with patch.object(DocumentModel, 'new_from_id', return_value=model):
            client = app.test_client()
            url = '/api/v1/documents/5978'
            expected = 'Rozdział\nTekst.\n' + caption
            assert client.get(url + '.txt').get_data(as_text=True) == expected
            assert client.get(url).get_json()['content'] == expected

        assert model.get_html_content() == '<p>Tekst.</p>\n\n<p>Ryc. 1. Łódź &amp; Poznań.</p>'
        assert model.get_intro() == 'Tekst. ' + caption
        assert model['content'] == raw

    def test_ocr_art_at_document_boundaries(self):
        noise = ".,.,.\r\n> ,..:' ; .<>\\ ,..'/ ::, ...'..\r\n...;\r\n"
        text = 'Pierwsza linia.\r\n\r\nOstatnia linia.\r\n'
        model = DocumentModel(chapter='Tytuł', content=noise + text + noise.rstrip())
        assert model._get_content() == text

    def test_keep_separators_numbers_and_short_lines(self):
        text = ('..........\n**********\n----------\n\n1.\nA. B.\n1918–1919\n'
                'Łódź ................. 3\n...\n')
        model = DocumentModel(chapter='Tytuł', content=text)
        assert model._get_content() == text

    def test_keep_isolated_punctuation_around_short_words(self):
        rule = '-<*>- -<*>- -<*>- -<*>- -<*>-'
        text = '\n'.join([rule, '...', 'Łan .....................', rule, '...'])
        model = DocumentModel(chapter='Tytuł', content=text)
        assert model._get_content() == text

    def test_get_intro(self):
        with app.test_request_context():
            model = DocumentModel(**{
                'id': 6224,
                'issue_id': 123,
                'chapter': u'DWIE BASZTY WEWNĘTRZNEGO MURU OBRONNEGO PRZY UL. MASZTALARSKIEJ',
                'content': u'Niewielu spacerujących ulicą Masztalarską wie, że po jej północnej stronie zachowały się do dzisiaj dwie baszty oraz odcinek muru zewnętrznego stanowiące pozostałości północno-zachodniego pierścienia średniowiecznych murów obronnych Poznania.',
            })

            assert model.get_intro(75) == u'Niewielu spacerujących ulicą Masztalarską wie, że po jej północnej...'

    @staticmethod
    def test_new_from_id():
        with app.test_request_context():
            query = """
SELECT id, title AS issue_name, document_id AS issue_id, published_year, read_time, chapter, content FROM wbc WHERE id = 453
            """.strip()

            get_sphinx_mock(query, [{
                'id': 453,
                'issue_id': 123
            }])
            assert DocumentModel.new_from_id(453)['issue_id'] == 123

            get_sphinx_mock(query, [])
            assert DocumentModel.new_from_id(453) is None
