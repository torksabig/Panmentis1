from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from pypdf import PdfReader


ROOT = Path('/Users/teodor/Documents/ChatGPT/Aether Applied')
OUTPUT = ROOT / 'output/pdf'
INK = colors.HexColor('#17191C')
GREY = colors.HexColor('#66696F')
PALE = colors.HexColor('#F5F5F5')
LINE = colors.HexColor('#E6E6E6')
pdfmetrics.registerFont(TTFont('Brand', '/System/Library/Fonts/Supplemental/Arial.ttf'))
pdfmetrics.registerFont(TTFont('Brand-Bold', '/System/Library/Fonts/Supplemental/Arial Bold.ttf'))
pdfmetrics.registerFontFamily('Brand', normal='Brand', bold='Brand-Bold')
STYLES = {
    'title': ParagraphStyle('title', fontName='Brand-Bold', fontSize=28, leading=32, textColor=INK, spaceAfter=8),
    'sub': ParagraphStyle('sub', fontName='Brand', fontSize=11, leading=16, textColor=GREY, spaceAfter=15),
    'body': ParagraphStyle('body', fontName='Brand', fontSize=10, leading=14.5, textColor=INK, spaceAfter=7),
    'heading': ParagraphStyle('heading', fontName='Brand-Bold', fontSize=12, leading=16, textColor=INK, spaceBefore=13, spaceAfter=7),
    'small': ParagraphStyle('small', fontName='Brand', fontSize=8.5, leading=12, textColor=GREY, spaceAfter=5),
    'cell': ParagraphStyle('cell', fontName='Brand', fontSize=9.2, leading=13, textColor=INK),
    'white': ParagraphStyle('white', fontName='Brand-Bold', fontSize=9, leading=12, textColor=colors.white),
    'amount': ParagraphStyle('amount', fontName='Brand-Bold', fontSize=29, leading=34, textColor=colors.white),
}


def text(content, style='body'):
    return Paragraph(content, STYLES[style])


def section(title, content):
    return [text(title, 'heading'), text(content)]


def table(rows, widths, header=True):
    result = Table(rows, colWidths=[width * mm for width in widths])
    rules = [('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 11), ('RIGHTPADDING', (0, 0), (-1, -1), 11), ('TOPPADDING', (0, 0), (-1, -1), 11), ('BOTTOMPADDING', (0, 0), (-1, -1), 11)]
    if header:
        rules += [('BACKGROUND', (0, 0), (-1, 0), INK), ('LINEBELOW', (0, 1), (-1, -1), .5, LINE)]
    else:
        rules += [('BACKGROUND', (0, 0), (-1, -1), PALE)]
    result.setStyle(TableStyle(rules))
    return result


def identities(recipient):
    return table([
        [text('<b>Tarjoaja</b><br/>H Timantti Autopesula<br/>HMD Autokorjaamo | 3339714-7', 'cell'), text(f'<b>Vastaanottaja</b><br/>{recipient}', 'cell')],
        [text('<b>Yhteyshenkilöt</b><br/>Teodor Hiidenlampi ja Hardi', 'cell'), text('<b>Pesulan yhteystiedot</b><br/>045 220 6422<br/>Hepolamminkatu 24, Tampere', 'cell')],
    ], [86, 86], header=False)


def price(amount, label):
    result = Table([[text(amount, 'amount'), text(label, 'white')]], colWidths=[91 * mm, 81 * mm])
    result.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), INK), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (-1, -1), 15), ('RIGHTPADDING', (0, 0), (-1, -1), 15), ('TOPPADDING', (0, 0), (-1, -1), 16), ('BOTTOMPADDING', (0, 0), (-1, -1), 16)]))
    return result


def render(story, filename, recipient):
    def frame(canvas, document):
        canvas.saveState()
        canvas.setFillColor(INK)
        canvas.rect(0, 284 * mm, 210 * mm, 13 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont('Brand-Bold', 10)
        canvas.drawString(19 * mm, 289 * mm, 'H. TIMANTTI')
        canvas.setFont('Brand', 7.5)
        canvas.drawRightString(191 * mm, 289 * mm, 'AUTOPESULA  /  TAMPERE')
        canvas.setFillColor(GREY)
        canvas.setFont('Brand', 8)
        canvas.drawString(19 * mm, 273 * mm, recipient.upper())
        canvas.drawRightString(191 * mm, 273 * mm, '30.10.2026')
        canvas.setStrokeColor(LINE)
        canvas.line(19 * mm, 18 * mm, 191 * mm, 18 * mm)
        canvas.drawString(19 * mm, 12 * mm, 'HMD Autokorjaamo  |  Y-tunnus 3339714-7  |  045 220 6422')
        canvas.drawRightString(191 * mm, 12 * mm, f'{document.page} / 2')
        canvas.restoreState()

    path = OUTPUT / filename
    document = SimpleDocTemplate(str(path), pagesize=(210 * mm, 297 * mm), leftMargin=19 * mm, rightMargin=19 * mm, topMargin=32 * mm, bottomMargin=26 * mm, title=f'H Timantti Autopesula - {recipient}', author='HMD Autokorjaamo')
    document.build(story, onFirstPage=frame, onLaterPages=frame)
    reader = PdfReader(path)
    assert len(reader.pages) == 2, (filename, len(reader.pages))
    saved_text = '\n'.join(page.extract_text() for page in reader.pages)
    for expected in ['3339714-7', 'Teodor Hiidenlampi', 'Hardi']:
        assert expected in saved_text, (filename, expected)
    print(path)
    return saved_text


ltp = [text('Pesupalvelutarjous', 'title'), text('Kolmen kuukauden yhteistyökokeilu', 'sub'), identities('LTP Logistics / Tampere<br/>Tampere@ltplogistics.fi')]
ltp += section('01 / Palvelu ja aikataulu', 'Pesupalvelu kuudelle täysperävaunulle ja kuudelle 2-3-akseliselle kuorma-autolle. Hintaan sisältyy <b>kaksi pesukertaa ajoneuvoa kohden kuukaudessa</b>, yhteensä 24 pesusuoritusta. Täysperävaunukaluston pesut toteutetaan sunnuntaisin sovitun aikataulun mukaan. Nouto sovitusta Tampereen toimipisteestä sisältyy hintaan.')
ltp.append(text('02 / Hinnoittelu', 'heading'))
ltp.append(table([
    [text('Palvelu', 'white'), text('Pesuja / kk', 'white'), text('€/pesu', 'white'), text('€/kk', 'white')],
    [text('Täysperävaunukaluston pesu', 'cell'), text('12', 'cell'), text('220,00', 'cell'), text('2 640,00', 'cell')],
    [text('Kuorma-auton ulko- ja sisäpesu<br/>sekä kontin puhdistus', 'cell'), text('12', 'cell'), text('150,00', 'cell'), text('1 800,00', 'cell')],
], [82, 27, 27, 36]))
ltp.append(Spacer(1, 5 * mm))
ltp.append(price('4 440,00 €', 'KUUKAUSIHINTA / ALV 0 %<br/>24 pesusuoritusta kuukaudessa'))
ltp.append(Spacer(1, 4 * mm))
ltp.append(text('Hintoihin lisätään kulloinkin voimassa oleva arvonlisävero.', 'small'))
ltp += section('03 / Kokeilujakso', 'Kolmen kuukauden määräaikainen kokeilujakso: <b>13 320,00 € alv 0 %</b> ja yhteensä 72 pesusuoritusta. Aloitus- ja päättymispäivä sekä kuukausittaisten pesujaksojen rajat sovitaan kirjallisesti. Sopimus päättyy kokeilujakson lopussa ilman erillistä irtisanomista. <b>Ei automaattista jatkoa:</b> jatkosta, hinnoista ja ehdoista sovitaan erikseen kirjallisesti.')
ltp += [PageBreak(), text('Selkeät palveluehdot', 'title'), text('Pakettihinnan sisältö, käytännön järjestelyt ja hyväksyminen', 'sub')]
ltp += section('04 / Vahvistettu kalusto ja pesusisältö', '<b>Kalusto ja pesusisältö on vahvistettu.</b> Ajoneuvotyypit, mitat, rekisteritunnukset sekä 18 metrin kaluston soveltuvuus on vahvistettu. Täysperävaunukaluston pesun kohde ja laajuus sekä kuorma-autojen ohjaamon, kuormatilan ja kontin puhdistuksen sisältö on sovittu. Kaikki sovittuun pesupalveluun kuuluvat työt sisältyvät pakettihintaan.<br/><br/><b>Nouto ja palautus.</b> Sovitaan nouto-osoite, avainten luovutus ja kuljetusajat. Nouto ja palautus sisältyvät pakettihintaan.')
ltp += section('05 / Kaikki sisältyy pakettihintaan', '<b>Kuukausihinta 4 440,00 € alv 0 % sisältää koko sovitun palvelukokonaisuuden</b> tarjouksessa määritellylle kalustolle ja pesumäärälle: 6 täysperävaunua ja 6 kuorma-autoa, kaksi pesua ajoneuvoa kohden kuukaudessa. Hintaan sisältyvät sovitut pesut ja puhdistukset, tarvittavat työvaiheet, pesuaineet ja tarvikkeet sekä ajoneuvojen nouto ja palautus. Myös palvelukokonaisuuteen kuuluvat erikoispuhdistus, desinfiointi ja jätteiden poisto sisältyvät hintaan. <b>Sovitusta palvelukokonaisuudesta ei veloiteta erillisiä lisätyö-, aine-, tarvike- tai kuljetusmaksuja.</b><br/><br/>Pesuaikataulut ja avainten luovutus sovitaan ennen kokeilujakson alkua.')
ltp += section('06 / Käsittely ja vastuut', 'Ajoneuvoja käsitellään huolellisesti niiden materiaalit ja käsittelyohjeet huomioiden. Noudossa todetut näkyvät vauriot dokumentoidaan. Palvelun aikana havaituista vahingoista ilmoitetaan tilaajalle viipymättä.<br/><br/>Ennen ajoneuvojen siirtämistä osapuolten tulee keskustella kuljettajien ajo-oikeuksista, vahinkovastuista, vakuutusturvasta ja omavastuista sekä tarkistaa nämä asiat yhdessä. Sovitut vastuut ja vakuutusturvan kattavuus vahvistetaan kirjallisesti ennen palvelun aloittamista.')
ltp += section('07 / Laskutus ja hyväksyminen', 'Laskutus kuukausittain: <b>4 440,00 € + arvonlisävero</b>. Maksuehto ja tarjouksen voimassaoloaika sovitaan kirjallisesti. Tilaus vahvistetaan, kun kokeilujakson päivämäärät ja muut avoimet ehdot on sovittu. Täsmennykset liitetään tilausvahvistukseen.')
ltp.append(Spacer(1, 6 * mm))
ltp.append(text('<b>Teodor Hiidenlampi ja Hardi</b><br/>H Timantti Autopesula / HMD Autokorjaamo<br/>045 220 6422 | Hepolamminkatu 24, Tampere'))
ltp_text = render(ltp, 'h-timantti-ltp-logistics-tarjous.pdf', 'LTP Logistics / Tampere')
assert '13 320,00' in ltp_text and '4 440,00' in ltp_text

tuomi = [text('Pesupalvelutarjous', 'title'), text('630813 / Paketti- ja kuorma-autojen pesupalvelut', 'sub')]
tuomi.append(table([[text('<b>TARJOUSLUONNOS - EI VIELÄ JÄTETTÄVÄKSI</b><br/>Pesumäärät, puhdistussisältö ja sopimusehdot on tarkistettava täydellisistä tarjouspyyntöasiakirjoista ennen jättämistä.', 'cell')]], [172], header=False))
tuomi.append(Spacer(1, 5 * mm))
tuomi.append(identities('Tuomi Logistiikka Oy<br/>Hankinta 630813'))
tuomi += section('01 / Tarjottava palvelu', 'Tarjoamme tavarakuljetuksissa käytettävien ajoneuvojen pesu- ja puhdistuspalvelut. Kalusto sopimuksen alkaessa: <b>8 kappaletta 2- ja 3-akselisia kuorma-autoja sekä 4 pakettiautoa</b>.<br/><br/>Palveluun sisältyvät ajoneuvojen nouto ja palautus tilaajan toimipisteeseen: <b>Niittyhaankatu 21, 33720 Tampere</b>. Työt tehdään lauantain klo 6.00 ja sunnuntain klo 22.00 välisenä aikana.')
tuomi.append(text('02 / Kokonaishinta', 'heading'))
tuomi.append(price('22 000,00 €', '12 KUUKAUDEN PAKETTI / ALV 0 %<br/>Nouto ja palautus sisältyvät hintaan'))
tuomi.append(Spacer(1, 4 * mm))
tuomi.append(text('Hintoihin lisätään kulloinkin voimassa oleva arvonlisävero.', 'small'))
tuomi.append(text('Hinta on tarkoitettu yksilöidylle palvelukokonaisuudelle. Pesukertojen määrää ei ole vahvistettu käytettävissä olevasta hankintakuvauksesta; sitä ei tulkita rajattomaksi pesupalveluksi. Lopullinen laajuus tarkistetaan ennen tarjouksen jättämistä.', 'small'))
tuomi += section('03 / Sopimuskausi', 'Sopimuskausi on <b>12 kuukautta</b>. Sen jälkeen tilaaja voi päättää toistaiseksi voimassa olevan optiokauden käyttämisestä. Optiokauteen, hinnantarkistuksiin ja sopimuksen päättämiseen sovelletaan tarjouspyynnön ja sopimusasiakirjojen ehtoja.')
tuomi += [PageBreak(), text('Laajuus ja viimeistely', 'title'), text('Tarjousluonnoksen tarkistuslista ennen jättämistä', 'sub')]
tuomi += section('04 / Hintaan sisältyvä työ on yksilöitävä', 'Täydellisistä tarjouspyyntöasiakirjoista vahvistetaan seuraavat tiedot. Alla oleva taulukko on luonnoksen viimeistelyä varten, ei uusi ehto hankinnalle.')
tuomi.append(table([
    [text('Palvelu', 'white'), text('Vahvistettava tieto', 'white')],
    [text('Pakettiautojen pesu / 4 ajoneuvoa', 'cell'), text('Pesun sisältö ja pesusuoritusten määrä / 12 kk', 'cell')],
    [text('Kuorma-autojen ulkopesu / 8 ajoneuvoa', 'cell'), text('Pesusuoritusten määrä / 12 kk', 'cell')],
    [text('Kuorma-autojen ulko- ja sisäpesu', 'cell'), text('Ohjaamon ja kuormatilan puhdistus; sisältyykö samoihin pesukertoihin vai erillisiin käynteihin', 'cell')],
], [74, 98]))
tuomi += section('05 / Käytännön toteutus', 'Nouto-, avain- ja palautusmenettelyt sekä viikonlopun pesuaikataulu määritellään tarjouspyynnön mukaisesti. Ajoneuvoja käsitellään huolellisesti materiaalit ja käsittelyohjeet huomioiden. Noudossa todetut näkyvät vauriot dokumentoidaan, ja palvelun aikana havaituista poikkeamista ilmoitetaan tilaajalle viipymättä.')
tuomi += section('06 / Yrityksen riskien tarkistus', 'Ennen jättämistä tarkistetaan hinnan kattavuus pesumäärille, noudolle, palautukselle ja viikonlopputyölle. Sopimusluonnoksesta tarkistetaan vakuutukset, vahinkovastuut, omavastuut, mahdolliset sanktiot, maksuehto sekä optiokauden hinnantarkistus- ja päättämisehdot.<br/><br/>Lisäkaluston, lisäpesujen ja erikoispuhdistuksen käsittely määräytyy hankinta-asiakirjojen mukaan. Lopulliseen tarjoukseen ei lisätä tarjouspyynnön vastaisia rajauksia, lisämaksuja tai vastuuehtoja.')
tuomi += section('07 / Tarjouksen jättäminen', 'Tarjous jätetään tarjouspyynnössä määrätyllä tavalla viimeistään <b>9.11.2026 klo 12.00 Suomen aikaa</b>. Kysymysten määräaika oli 26.10.2026 klo 12.00.<br/><br/>Laskutus, tarjouksen voimassaoloaika ja muut sopimusehdot täydennetään hankinta-asiakirjojen mukaisesti. Tämä luonnos ei osoita, että kaikkien tarjouspyynnön vaatimusten täyttyminen olisi jo tarkistettu.')
tuomi_text = render(tuomi, 'h-timantti-tuomi-logistiikka-tarjousluonnos.pdf', 'Tuomi Logistiikka Oy')
assert '22 000,00' in tuomi_text and 'TARJOUSLUONNOS' in tuomi_text
