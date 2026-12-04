from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak


ROOT = Path('/Users/teodor/Documents/ChatGPT/Aether Applied')
OUTPUT = ROOT / 'output/pdf/h-timantti-autopesula-ltp-tarjous.pdf'
pdfmetrics.registerFont(TTFont('Arial', '/System/Library/Fonts/Supplemental/Arial.ttf'))
pdfmetrics.registerFont(TTFont('Arial-Bold', '/System/Library/Fonts/Supplemental/Arial Bold.ttf'))
pdfmetrics.registerFontFamily('Arial', normal='Arial', bold='Arial-Bold')
NAVY = colors.HexColor('#152D3B')
TEAL = colors.HexColor('#087E83')
LIGHT = colors.HexColor('#EEF5F6')
GREY = colors.HexColor('#546672')
styles = {
    'title': ParagraphStyle('title', fontName='Arial-Bold', fontSize=25, leading=29, textColor=NAVY, spaceAfter=9),
    'subtitle': ParagraphStyle('subtitle', fontName='Arial', fontSize=11, leading=16, textColor=GREY, spaceAfter=15),
    'heading': ParagraphStyle('heading', fontName='Arial-Bold', fontSize=12, leading=16, textColor=TEAL, spaceBefore=13, spaceAfter=7),
    'body': ParagraphStyle('body', fontName='Arial', fontSize=10, leading=14.5, textColor=NAVY, spaceAfter=7),
    'small': ParagraphStyle('small', fontName='Arial', fontSize=8.5, leading=12, textColor=GREY, spaceAfter=5),
    'cell': ParagraphStyle('cell', fontName='Arial', fontSize=9, leading=12, textColor=NAVY),
    'header': ParagraphStyle('header', fontName='Arial-Bold', fontSize=8, leading=11, textColor=colors.white),
    'price': ParagraphStyle('price', fontName='Arial-Bold', fontSize=22, leading=28, textColor=NAVY),
}


def paragraph(text, kind='body'):
    return Paragraph(text, styles[kind])


def section(title, text):
    return [paragraph(title, 'heading'), paragraph(text)]


def decorate(canvas, document):
    canvas.saveState()
    canvas.setFillColor(TEAL)
    canvas.rect(0, 287 * mm, 210 * mm, 10 * mm, fill=1, stroke=0)
    canvas.setFont('Arial-Bold', 9)
    canvas.setFillColor(NAVY)
    canvas.drawString(19 * mm, 278 * mm, 'H TIMANTTI AUTOPESULA')
    canvas.setFont('Arial', 8)
    canvas.setFillColor(GREY)
    canvas.drawRightString(191 * mm, 278 * mm, 'LTP LOGISTICS  |  30.10.2026')
    canvas.setStrokeColor(colors.HexColor('#D7E2E5'))
    canvas.line(19 * mm, 18 * mm, 191 * mm, 18 * mm)
    canvas.setFont('Arial', 8)
    canvas.drawString(19 * mm, 12 * mm, 'HMD Autokorjaamo  |  Y-tunnus 3339714-7')
    canvas.drawRightString(191 * mm, 12 * mm, f'{document.page} / 2')
    canvas.restoreState()


story = [paragraph('Pesupalvelutarjous', 'title'), paragraph('LTP Logistics / Tampere - kolmen kuukauden yhteistyökokeilu', 'subtitle')]
metadata = Table([
    [paragraph('<b>Palvelun nimi</b><br/>H Timantti Autopesula', 'cell'), paragraph('<b>Tarjoaja / sopimusosapuoli</b><br/>HMD Autokorjaamo<br/>Y-tunnus 3339714-7', 'cell')],
    [paragraph('<b>Yhteyshenkilöt</b><br/>Teodor Hiidenlampi ja Hardi', 'cell'), paragraph('<b>Vastaanottaja</b><br/>LTP Logistics / Tampere<br/>Tampere@ltplogistics.fi', 'cell')],
], colWidths=[86 * mm, 86 * mm])
metadata.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), LIGHT), ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 12), ('RIGHTPADDING', (0, 0), (-1, -1), 12), ('TOPPADDING', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 10)]))
story.append(metadata)
story += section('01  Palvelu ja aikataulu', 'Palvelu koskee kuutta täysperävaunua ja kuutta 2-3-akselista kuorma-autoa. Hintaan sisältyy <b>kaksi pesukertaa ajoneuvoa kohden kuukaudessa</b>, yhteensä 24 pesusuoritusta kuukaudessa. Ajoneuvojen nouto sovitusta Tampereen toimipisteestä sisältyy hintaan. Täysperävaunukaluston pesut tehdään sunnuntaisin sovittavan aikataulun mukaisesti.')
story.append(paragraph('02  Hinnat', 'heading'))
rows = [
    [paragraph('Palvelu', 'header'), paragraph('Pesuja / kk', 'header'), paragraph('Hinta / pesu', 'header'), paragraph('Yhteensä / kk', 'header')],
    [paragraph('Täysperävaunukaluston pesu*', 'cell'), paragraph('12', 'cell'), paragraph('220,00 €', 'cell'), paragraph('2 640,00 €', 'cell')],
    [paragraph('Kuorma-auton ulko- ja sisäpesu<br/>sekä kontin puhdistus*', 'cell'), paragraph('12', 'cell'), paragraph('150,00 €', 'cell'), paragraph('1 800,00 €', 'cell')],
    [paragraph('<b>Kuukausihinta</b>', 'cell'), paragraph('<b>24</b>', 'cell'), paragraph('', 'cell'), paragraph('<b>4 440,00 €</b>', 'cell')],
]
price_table = Table(rows, colWidths=[81 * mm, 23 * mm, 32 * mm, 36 * mm])
price_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), NAVY), ('BACKGROUND', (0, -1), (-1, -1), LIGHT), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (-1, -1), 9), ('RIGHTPADDING', (0, 0), (-1, -1), 9), ('TOPPADDING', (0, 0), (-1, -1), 11), ('BOTTOMPADDING', (0, 0), (-1, -1), 11), ('LINEBELOW', (0, 1), (-1, 2), .5, colors.HexColor('#D7E2E5'))]))
story.append(price_table)
story.append(Spacer(1, 7 * mm))
story.append(paragraph('<b>Kaikki hinnat ovat alv 0 %.</b> Hintoihin lisätään kulloinkin voimassa oleva arvonlisävero.'))
story.append(paragraph('* Pesun tarkka kohde ja sisältö vahvistetaan kirjallisesti ennen tilausta; katso sivu 2.', 'small'))
story += section('03  Kolmen kuukauden kokeilujakso', 'Kokeilujakson kokonaishinta on <b>13 320,00 € alv 0 %</b>, ja siihen sisältyy yhteensä 72 pesusuoritusta. Aloitus- ja päättymispäivä sekä kuukausittaisten pesujaksojen rajat sovitaan kirjallisesti. Sopimus päättyy kolmen kuukauden jälkeen ilman erillistä irtisanomista. Jatkosta ja sen ehdoista sovitaan erikseen kirjallisesti; automaattista jatkoa ei ole.')
story.append(PageBreak())
story += [paragraph('Palvelun ehdot', 'title'), paragraph('Selkeä työn rajaus ja kirjallinen tilausvahvistus', 'subtitle')]
story += section('04  Vahvistettavat tiedot ennen tilausta', '<b>Kalusto:</b> tarkat ajoneuvotyypit, mitat ja rekisteritunnukset. Mainitun 18 metrin kaluston soveltuvuus vahvistetaan ennen palvelun aloittamista.<br/><br/><b>Pesusisältö:</b> täysperävaunun osalta vahvistetaan, koskeeko hinta pelkkää perävaunua vai koko yhdistelmää sekä mitä pesuun kuuluu. Kuorma-auton osalta vahvistetaan ohjaamon, kuormatilan ja kontin puhdistukseen kuuluvat työt.<br/><br/><b>Nouto ja palautus:</b> sovitaan nouto-osoite, avainten luovutus, kuljetusjärjestelyt ja palautusaika. Nouto sisältyy hintaan; palautuksen sisältymisestä hintaan tai erillisestä hinnasta sovitaan kirjallisesti.')
story += section('05  Lisätyöt ja tilaajan valmistelut', 'Kuukausihinta kattaa vain sivulla 1 määritellyn kaluston ja pesumäärän. Lisäajoneuvot, lisäpesut ja muutokset hinnoitellaan erikseen ja hyväksytään kirjallisesti ennen toteutusta. Erikoispuhdistus, desinfiointi, jätteiden poisto ja muu tavanomaisesta pesusta poikkeava työ eivät sisälly hintaan, ellei niistä sovita erikseen.<br/><br/>Tilaaja huolehtii puhdistettavien kuormatilojen ja konttien tyhjentämisestä sekä ajoneuvojen saatavuudesta sovittuna aikana. Peruutusten, myöhästymisten ja pääsyn estymisen vaikutus pesukertoihin ja kustannuksiin sovitaan ennen kokeilujakson alkua. Käyttämättömien pesukertojen hyvitystä tai siirtoa ei oleteta automaattiseksi, vaan menettelystä sovitaan kirjallisesti.')
story += section('06  Ajoneuvojen käsittely ja vastuut', 'Ajoneuvoja käsitellään huolellisesti niiden materiaalit ja käsittelyohjeet huomioiden. Noudossa todetut näkyvät vauriot ja poikkeamat dokumentoidaan. Palvelun aikana havaituista vahingoista ilmoitetaan viipymättä.<br/><br/>Ennen ajoneuvojen siirtämistä varmistetaan kuljettajien ajo-oikeudet ja sovitaan vahinkovastuista, vakuutusturvasta sekä omavastuista. Tämä tarjous ei sisällä vakuutusta tai vastuukattoa koskevaa vahvistusta; nämä ehdot on sovittava ennen palvelun aloitusta.')
story += section('07  Laskutus ja hyväksyminen', 'Palvelu laskutetaan kuukausittain, 4 440,00 € + arvonlisävero. Maksuehto ja tarjouksen voimassaoloaika sovitaan kirjallisesti. Tilaus vahvistetaan vasta, kun pesusisältö, kokeilujakson päivämäärät ja tämän sivun avoimet ehdot on sovittu. Sovitut täsmennykset liitetään tilausvahvistukseen.')
story.append(Spacer(1, 5 * mm))
story.append(paragraph('<b>H Timantti Autopesula</b><br/>HMD Autokorjaamo | Y-tunnus 3339714-7<br/>Teodor Hiidenlampi ja Hardi'))
document = SimpleDocTemplate(str(OUTPUT), pagesize=(210 * mm, 297 * mm), rightMargin=19 * mm, leftMargin=19 * mm, topMargin=27 * mm, bottomMargin=26 * mm, title='H Timantti Autopesula - LTP Logistics pesupalvelutarjous', author='HMD Autokorjaamo')
document.build(story, onFirstPage=decorate, onLaterPages=decorate)
print(OUTPUT)
