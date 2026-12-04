# Tiimin CRM: Attion käyttöliittymäkartta ja toteutussuunnitelma

Päivitetty 4.12.2026. Tämä suunnitelma perustuu Panmentis Attio -työtilan näkyvien CRM-, aktiviteetti-, tehtävä-, lista- ja raporttinäkymien läpikäyntiin sekä tämän koodikannan nykyiseen CRM-ratkaisuun.

## Tavoite

Rakennetaan myyjille kevyt ja nopea selain-CRM, jossa he voivat etsiä yrityksiä, napata sopivan liidin itselleen, soittaa tai lähettää viestin, kirjata tuloksen ja nähdä heti seuraavan tehtävän. Esihenkilö voi pyytää uuden haun sisäisesti ja seurata sen valmistumista.

Käyttöliittymä voi seurata Attion runkoa: vasen navigaatio, yläpalkin haku ja pikatoiminnot, keskellä suodatettava taulukko tai kanban, valitun tietueen sivupaneeli sekä aikajanan aktiviteetit. Toteutetaan sama käyttörakenne, mutta oma visuaalinen ilme ja selkeämpi myyntityönkulku.

## Attiosta kartoitettu rakenne

| Näkymä | Havaitut toiminnot ja tietorakenne | Suunnitelman kannalta olennainen havainto |
|---|---|---|
| Etusivu | Tapaamiset päivävalitsimella, edellinen/seuraava päivä, tapaamisfiltterit; tehtävälista ja uusi tehtävä; AI-kenttä kokousvalmisteluun | Hyvä päivittäinen työpöytä: tämän päivän tapahtumat ja erääntyvät työt samassa näkymässä |
| Yritykset | Taulukko, tallennettu näkymä, sarakkeet, haku/suodatus, lajittelu, tuonti/vienti, uusi yritys, tietuevalikko, jakaminen/kommentit | Sarakkeet ovat valittavissa; yritystietueesta pääsee yhteystietoihin ja historiaan |
| Henkilöt | Taulukko, viimeksi kontaktoidut -näkymä, sarakkeet, suodattimet, lajittelu, tuonti/vienti ja uuden henkilön lomake | Henkilö ja yritys ovat erillisiä mutta linkitettyjä tietueita. Tässä työtilassa näkyi 130 henkilöä. |
| Yrityksen tietue | Tietueen perustiedot; listajäsenyys; Overview, Activity, Emails, Calls, Team, Notes, Tasks ja Files -välilehdet; muokkaa, suosikit, sähköposti, uusi muistiinpano/tehtävä | Tietueen sivupaneeli ja tapahtumahistoria kannattaa kopioida rungon tasolla |
| Aktiviteetti | Filtterit; aktiviteetin kirjaus; tapaamisen lomakkeessa otsikko, yhteenveto, päivä/aika, osallistujat ja linkitetyt tietueet | Puhelun ja tapaamisen kirjaus kuuluu suoraan tietueen yhteyteen. Puhelun kirjaus oli Plus-lukittu. |
| Tehtävät | Eräpäivä, teksti, omistaja, linkitetyt tietueet; lajittelu ja ryhmittely; valmis-tehtävien näyttö | Jokaiselle aktiiviselle liidille pakollinen seuraava askel ja päiväys |
| Listat | Uusi lista avaa mallivalinnan tai alusta aloittamisen; tietue lisätään erillisellä “Add to list” -toiminnolla | Listat ovat segmenttejä/työjonoja. Valmiissa VC Deal Flow -mallissa oli kanban ja kenttiä kuten vaihe, omistaja, menetetty syy; listaa ei luotu testissä. |
| Muistiinpanot | Muistiinpano sidotaan henkilöön tai yritykseen; mallipohjat | Käytä aikaleimattuun keskustelumuistioon, älä piilota seuraavaa tehtävää muistiinpanoihin |
| Sähköposti | Drafts, Outbox, Templates, Compose; vastaanottaja, cc/bcc, aihe, runko, liitteet, muuttujat ja allekirjoitus | Lähetys- ja massalähetystoiminnot jätettiin testaamatta; puhelun ja tapaamisen kirjaaminen on MVP:ssä ensisijainen |
| Puhelut | Puhelutallennuksen upgrade-sivu | Tallennus ja transkriptio eivät kuulu ilmaisen MVP:n riippuvuuksiin |
| Raportit | Tallennetut koontinäytöt, uudet raportit, suodatus, ryhmittely ja kaaviot | Perusmittarit voi tehdä itse tietomallin päälle; historialliset arvot/aikavaihe- ja funnel-raportit olivat osin Pro/Plus-lukittuja |
| Sekvenssit | Upgrade-sivu; automaattiset sähköpostit ja follow-upit | Ohitetaan MVP:ssä; automatisoitu outreach lisää sekä kustannusta että lähetysriskiä |
| Työnkulut | Uusi työnkulku avaa Editor, Runs ja Settings -välilehdet sekä AI-kuvauksen, valmiit esimerkit ja “Start from scratch” | Käyttöliittymä on olemassa, mutta live-tilaan tai ulkoiseen toimintaan ei menty |

### Ilmaisversion rajoitukset, jotka näkyivät käyttöliittymässä

- Sekvenssit, puhelutallennus, puhelun kirjaus, mukautetut aktiviteetit sekä osa kentistä ja raporteista ehdottivat Plus/Pro-pakettia.
- Yrityksen ARR-kenttä ja työntekijämäärä olivat Plus-merkittyjä, rahoitustiedot Pro-merkittyjä. Henkilön sähköposti- ja kalenterivuorovaikutuskentät olivat Plus-merkittyjä.
- Ominaisuuksien käyttöä ei siis kannata suunnitella sen varaan, että Attion ilmaisversio kattaa koko myyntiprosessin.

## Suositeltu tuote: kolme pääaluetta

### 1. Liidit — myyjän ensisijainen näkymä

Taulukon oletussarakkeet:

`Yritys | Alue | Segmentti | Kontakti ja rooli | Puhelin | Sähköposti | Omistaja | Vaihe | Viimeisin yhteydenotto | Seuraava tehtävä | Eräpäivä | Lähde`

Päänäkymän painikkeet: haku, suodatus, lajittelu, sarakevalinta, vaihto Taulukko/Kanban, `Ota liidi`, `Lisää yritys`, `Pyydä hakua`, tuonti CSV:stä. Tallennetut näkymät: `Vapaat liidit`, `Omat liidit`, `Tänään`, `Myöhässä`, `Ei yhteyshenkilöä`, `Voitetut` ja `Hävitty/nurture`.

`Ota liidi` asettaa omistajan atomisesti kirjautuneeksi käyttäjäksi, omistuksen aikaleiman ja vaiheen `Työstettävä`. Jos toinen myyjä ehti ottaa saman tietueen, näytetään uusi omistaja ja annetaan valita toinen liidi. Tämä estää tuplatyön.

### 2. Yrityksen/henkilön tietue

Valitun yrityksen oikealle avautuva paneeli tai oma sivu näyttää:

- yrityksen nimi, verkkotunnus, sijainti, toimiala/segmentti, lähde ja lähteen tarkistuspäivä
- linkitetyt henkilöt rooleineen; päätöksentekijälle nimi, tehtävänimike ja julkinen/varmennettu suora puhelin tai vaihde selvästi merkittynä
- omistaja, liidin vaihe, prioriteetti ja perustelu
- painikkeet `Soitto kirjattu`, `Sähköposti kirjattu`, `Tapaaminen`, `Muistiinpano` ja `Luo tehtävä`
- aikajana, jossa jokainen yhteydenotto ja vaiheenvaihto näkyy käyttäjän ja aikaleiman kanssa
- seuraava tehtävä ja eräpäivä näkyvästi ylhäällä

Yksi yritys voi olla useassa haussa, mutta sillä on yksi yhteinen yritystietue. Kontaktit ovat erillisiä ja yritykseen liitettyjä. Näin duplikaatit eivät synnytä erillisiä “samaa firmaa” -liidejä eri myyjille.

### 3. Hakupyynnöt — sisäinen työnjono

Lomake pyytää: kohdealueet, toimiala/yritystyyppi, haettava kontaktin rooli (esim. toimitusjohtaja, CFO tai tekninen johto), rajaus, määrä, prioriteetti, pyytäjä ja perustelu. Pyynnön tila on `Uusi → Selvityksessä → Valmis` tai `Lisätietoa tarvitaan / Hylätty`. Pyytäjä näkee tilan ja kommentit. Valmiit liidit lisätään saatavilla olevaan yhteiseen pooliin lähde- ja varmennustiedon kanssa.

## Tietomallin luonnos

- **Yritys:** nimi, Y-tunnus/rekisteritunnus, domain, verkkosivu, alue, kunta, toimiala, kokoarvio, lähde, lähteen URL, tarkistettu pvm, tietojen tila.
- **Kontakti:** yritys, nimi, tehtävänimike/rooli, puhelin, puhelimen tyyppi (suora/vaihde), sähköposti, LinkedIn, lähde ja varmennuspäivä.
- **Liidi / mahdollisuus:** yritys, kampanja/hakupyyntö, vaihe, prioriteetti, omistaja, omistuksen aikaleima, arvioitu arvo (vapaaehtoinen), syy/kiinnostus, viimeisin yhteys, seuraava tehtävä ja eräpäivä, häviämisen syy.
- **Aktiviteetti:** liidi/yritys/kontakti, tyyppi, suunta, tulos, aika, kirjaaja, yhteenveto, sovitut asiat ja seuraava askel.
- **Tehtävä:** otsikko, omistaja, eräpäivä, status, linkitetty liidi ja muistutus.
- **Hakupyyntö:** kriteerit, pyytäjä, käsittelijä, tila, määrä, kommentit ja löydetyt tietueet.
- **Audit-tapahtuma:** kuka muutti omistajaa, vaihetta tai tietoja ja milloin.

## Toteutuspolku tässä repossa

Tässä projektissa on jo paikallinen Company Brain -CRM-koonti. `company_brain/crm.py` lukee Notionista liidit/diilit, putket ja vaiheet tallennettuun paikalliseen tilannekuvaan. `static/company_brain_crm.js` näyttää vain `Next actions`, `Overdue`, `Missing info` ja `Pipeline` -korttilistauksen sekä manuaalisen päivityksen. `db/schema.sql` sisältää alustavat `companies`, `contacts`, `opportunities` ja `interactions`-taulut. Nykyinen toteutus on dokumentaation mukaan paikallinen, yhden käyttäjän ja CRM:n osalta vain luku -tilassa; se ei vielä sovellu tiimin jaettuun kirjoittavaan CRM:ään.

1. **Määrittele myyntivaiheet ja liidien omistussäännöt.** Aloitusvaiheet: `Uusi → Varaamaton → Työstettävä → Kontaktoitu → Keskustelu → Tarjous → Voitettu/Hävitty/Nurture`. Pidä vaiheet lyhyinä; kirjaa jokaiselle poistumisehto.
2. **Tee klikattava käyttöliittymäluonnos.** Tee Attio-rungon mukaiset Leads-taulukko, kanban, tietuepaneeli, My tasks ja Search requests. Vahvista työnkulku myyjän kanssa ennen tietokantamuutoksia.
3. **Siirrä pysyvä tiimidata jaettuun tietokantaan.** Hyödynnä nykyisiä taululuonnoksia, lisää käyttäjät, stage-history, search requests, taskit, lähde-/varmennustiedot ja audit. Lisää kirjautuminen ja rivikohtaiset käyttöoikeudet ennen julkista/tiimin tuotantokäyttöä.
4. **Toteuta liidien haku ja omaksi ottaminen.** Haku toimii yrityksen, alueen, toimialan, henkilön, roolin ja omistajan mukaan. `Claim` tehdään palvelimella transaktiona. Jokaisessa aktiivisessa liidissä on omistaja tai se näkyy vapaana, ja aina yksi seuraava askel päivämäärineen.
5. **Toteuta loki ja tehtäväpäivä.** Aktiviteetin tallennus luo aikajanan tapahtuman; seuraavan tehtävän lisäys onnistuu samasta lomakkeesta. Kotinäkymä näyttää omat myöhässä olevat ja tänään erääntyvät tehtävät.
6. **Tee sisäinen hakupyyntöjono ja perusraportit.** Raportit: aktiiviset vaiheen mukaan, vapaat/omistetut, kontaktointien määrä viikossa, myöhästyneet follow-upit ja voitto/häviö. Raportti perustuu CRM-dataan, ei maksulliseen Attio-ominaisuuteen.
7. **Tuo nykyinen 133 yrityksen liidilista vasta validoinnin jälkeen.** Esikäsittele duplikaatit domainilla/Y-tunnuksella, mapita kentät ja säilytä tuontitiedoston alkuperä sekä lähde. Tuo ensin testierä ja tarkista kenttien osumat ennen koko listaa.

## Ilmaisen käytön kustannusraja

Itse tehty ohjelmisto ei peri Attion käyttäjä- tai tietuerajaa, mutta “ilmainen” ei automaattisesti tarkoita tuotantokäytön nollakustannusta: jaettu tietokanta, varmuuskopiot, tunnistautuminen, domain ja ylläpito vaativat palvelun tai oman palvelimen. Nykyinen localhost-ratkaisu ei saa olla työntekijöiden etäkäytössä sellaisenaan. Toteutetaan ensin prototyyppi nykyiseen UI-rakenteeseen, mutta otetaan tiimijako käyttöön vasta autentikoinnin, roolien, varmuuskopioinnin ja auditoinnin kanssa.

## Valmiuskriteerit

- Myyjä löytää yrityksen muutamalla sanalla ja suodattaa alueen, toimialan, roolin ja vapaat liidit.
- Myyjä voi napata liidin itselleen ilman kilpailijan päälle kirjoittamista.
- Puhelun tulos ja seuraava tehtävä tallentuvat saman yritystietueen historiaan.
- Jokaisella aktiivisella liidillä näkyvät omistaja, vaihe ja seuraavan askeleen eräpäivä.
- Haku voidaan pyytää sovitulla lomakkeella ja seurata valmiiksi asti.
- Tietueen lähde, suoran numeron/vaihteen ero ja tarkistuspäivä voidaan nähdä.
- Tiimin jäsen näkee vain hänelle sallitut tiedot; jokainen olennainen muutos jää audit-lokiin.
- Taulukko, kanban ja tietuepaneeli toimivat sekä normaalilla näytöllä että kannettavan tietokoneen leveydellä.

## Testauksen rajaus ja työtilaan jäänyt luonnos

Näkymiä ja lomakkeita avattiin lukutilassa. Sähköpostia ei lähetetty, pakettia ei ostettu, työtilan käyttöoikeuksia ei muutettu eikä liiditietueita muokattu. Uuden listan lisäys keskeytettiin ennen listan luontia. Tapaamislomake avattiin, mutta sitä ei tallennettu.

Työnkulun `New workflow` loi työtilaan `Untitled Workflow` -luonnoksen. Sen valikossa näkyi `Discard workflow`, mutta seuraava vahvistus sanoi “This cannot be undone”, joten poistamista ei vahvistettu. Aiemmassa kartoituksessa myös Notes-näkymän kautta syntyi tyhjä `Untitled Template`. Nämä kaksi testiluonnosta ovat ainoat huomatusti syntyneet UI-muutokset; jos haluat poistaa ne, vahvista poisto erikseen.

Kuvakaappaukset toimitettiin kartoituskeskustelussa Attio-etusivusta, yritys-/henkilölistoista, sekvensseistä, työnkulusta ja raportoinnista. Niitä ei tallennettu tähän repoosi tiedostoiksi.
