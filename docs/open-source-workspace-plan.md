# Panmentis: open source and company workspace

**Status: implementation baseline, 6 December 2026.** This repository contains the
Panmentis Python web app. It does not contain Twenty CRM source. The separate
`twenty-main` download is upstream source; use its own license and attribution if
it is separately obtained or deployed.

## English

### What is implemented

- Local development remains loopback-only, single-user, and SQLite-backed.
- The AWS CDK profile now defines a single-company deployment with Cognito-hosted
  sign-in and required MFA, ALB authentication, TLS-only public entry, two web
  tasks, a separate background worker, shared private PostgreSQL, Secrets Manager,
  CloudWatch logs, and 14-day RDS automated backups.
- The app supports PostgreSQL for task queues and the local CRM tables. Worker
  claiming uses PostgreSQL row locks. Local SQLite remains supported.
- Optional Kimi MCP inference runs from the background worker. It uses a
  conservative configured per-call reservation because that MCP endpoint does not
  return token usage to this client. Task, daily, tool-call, input-size, and runtime
  limits remain active.
- The read-only Twenty REST connector supports company record reads, a localized
  Companies schema viewer, and an optional worker tool to search by company name or
  domain. The Twenty API key is server-side; the model cannot write CRM records.
- Apache-2.0 is selected for Panmentis source and documentation. `NOTICE` excludes
  research/contact datasets, generated reports, and imported files from that grant.
  No Twenty source is included in this repository.

### Not yet verified

The AWS stack has not been synthesized or deployed in the company's AWS account.
Online login, employee access, two-user persistence, backup restore, and rollback
have not been exercised. The app creates its tables idempotently at startup, but it
does not yet have a versioned database migration framework. This is a
single-company workspace foundation, not a multi-tenant SaaS. Authenticated company
employees share access; app-level roles and per-user data permissions are not
implemented. The full Panmentis interface is not translated; only the Twenty schema
viewer has English/Finnish selection.

A release review is still needed for Git history. This branch removes research data,
generated output, and site archives from the tracked source tree while keeping local
copies on the developer's machine; `.gitignore` prevents them from being re-added.
Earlier public commits still contain the old files. The Docker build also excludes
these directories and local secret files. Review/clean the public Git history and
third-party material before redistributing source archives.

### AWS configuration

See [`infra/cdk/README.md`](../infra/cdk/README.md) for the full setup guide. A company
provides its own AWS profile, HTTPS domain and matching ACM certificate, unique
Cognito domain prefix, optional Twenty HTTPS URL and API-key secret, and optional
Kimi MCP secret or Bedrock model configuration. Credentials are injected into
containers through Secrets Manager. The stack does not know or contain company
credentials.

### Next tracked implementation

[Issue #3](https://github.com/torksabig/Panmentis1/issues/3) tracks the remaining
online deployment acceptance work:

1. Synthesize and deploy in the company-owned AWS account; validate OAuth callback,
   HTTPS, sign-in, and user onboarding.
2. Exercise two separate employee sessions and verify shared records persist through
   web task replacement and worker restart.
3. Add versioned schema migrations and a repeatable, reversible application upgrade.
4. Exercise an RDS point-in-time restore and document measured recovery steps.
5. Add application access/audit records, operational alarms, and app-level roles if
   the company requires role separation.
6. Review public Git history and all tracked datasets/contact information before a
   tagged source release.

Use pull requests and keep the README and issue acceptance criteria aligned with
what has actually been deployed and recovered.

### Language and licensing boundary

The code and infrastructure here are Panmentis. Twenty is a separate CRM product;
its API connector is a small independent integration. If Twenty source is later
bundled, preserve its AGPLv3 and Twenty Application Exception notices, and review
files marked `@license Enterprise` separately. The upstream Twenty source archive
already includes Finnish and English locale catalogs and its own self-hosting
options; those assets do not make this app's entire interface bilingual.

## Suomeksi

### Toteutettu perusta

- Paikallinen kehitys pysyy yhden käyttäjän SQLite-esikatseluna, joka kuuntelee vain
  loopback-osoitteessa.
- AWS CDK määrittelee yhden yrityksen julkaisun: Cognito-kirjautuminen ja pakollinen
  MFA, ALB-tunnistautuminen, vain HTTPS-yhteys, kaksi web-instanssia, erillinen
  taustatyöntekijä, yhteinen yksityinen PostgreSQL, Secrets Manager, CloudWatch-lokit
  sekä RDS:n 14 päivän automaattiset varmuuskopiot.
- Sovellus tukee PostgreSQL:ää tehtäväjonolle ja CRM-tauluille. Työntekijät varaavat
  tehtäviä tietokannan rivitasolukoilla. Paikallinen SQLite toimii edelleen.
- Valinnainen Kimi MCP -päättely ajetaan taustatyöntekijässä. Koska MCP ei palauta
  tälle sovellukselle token-käyttöä, kustannukset kirjataan ylläpitäjän määrittämällä
  varovaisella kiinteällä varauksella kutsua kohti. Tehtävä-, päivä-, työkalu-,
  syöte- ja aikarajat pysyvät käytössä.
- Twenty REST -liitin lukee yrityksiä, näyttää Companies-kentät suomeksi tai
  englanniksi ja tarjoaa valinnaisen nimellä tai verkkotunnuksella hakevan työkalun.
  API-avain pysyy palvelimella, eikä mallilla ole CRM-kirjoitusoikeutta.
- Panmentis-koodille ja dokumentaatiolle on lisätty Apache-2.0-lisenssi. `NOTICE`
  rajaa tutkimus- ja yhteystietoaineistot, luodut raportit sekä tuodut tiedostot sen
  ulkopuolelle. Twenty-lähdekoodia ei ole tässä repositoriossa.

### Vielä varmentamatta

AWS-pinoa ei ole syntetisoitu eikä julkaistu yrityksen AWS-tilillä. Verkossa toimivaa
kirjautumista, työntekijäkäyttöä, kahden käyttäjän yhteisiä tietoja, palautusta
varmuuskopiosta tai käyttöönoton peruutusta ei ole kokeiltu. Taulut luodaan
käynnistyksen yhteydessä, mutta versioitua tietokantamigraatiojärjestelmää ei vielä
ole. Tämä on yhden yrityksen työtilapohja, ei moniasiakasohjelmisto. Kirjautuneilla
käyttäjillä on yhteinen pääsy tietoihin; sovellustason rooleja tai käyttäjäkohtaisia
datakäyttöoikeuksia ei vielä ole. Koko Panmentis-käyttöliittymää ei ole käännetty;
vain Twenty-kenttänäkymässä voi valita suomen tai englannin.

Git-historia on vielä tarkistettava. Tämä haara poistaa tutkimusdatat, luodut
tiedostot ja sivustoarkistot Gitin seurannasta mutta säilyttää paikalliset kopiot
kehittäjän koneella; `.gitignore` estää niiden lisäämisen uudelleen. Aiemmat julkiset
commitit sisältävät edelleen vanhat tiedostot. Docker-kuva sulkee myös nämä hakemistot
ja paikalliset salaisuudet pois. Puhdista julkinen Git-historia ja tarkista kolmannen
osapuolen aineistot ennen lähdepaketin jakamista.

### AWS-asetukset

Katso [`infra/cdk/README.md`](../infra/cdk/README.md). Yritys määrittää oman AWS-
profiilin, HTTPS-verkkotunnuksen ja ACM-varmenteen, yksilöllisen Cognito-verkkotunnuksen
sekä tarvittaessa Twenty HTTPS -osoitteen ja API-avaimen tai Kimi MCP -salaisuuden/
Bedrock-mallin. Tunnukset välitetään kontteihin Secrets Managerin kautta. Yrityksen
tunnuksia ei tallenneta tähän repositorioon.

### Seuraava seurattu toteutustyö

[Issue #3](https://github.com/torksabig/Panmentis1/issues/3) seuraa verkkotyötilan
jäljellä olevaa hyväksyntätyötä: julkaise ja varmista AWS-tilillä; kokeile
kirjautumista ja kahden työntekijän yhteiskäyttöä; lisää versioidut migraatiot ja
peruutettava päivitys; kokeile RDS-palautusta; lisää tarvittavat auditointi-,
hälytys- ja roolitoiminnot; ja tarkista julkinen Git-historia sekä yhteystiedot
ennen lähdejulkaisua.

Panmentis ja Twenty ovat erillisiä tuotteita. Jos Twenty-lähdekoodia myöhemmin
paketoidaan mukaan, säilytä AGPLv3- ja Twenty Application Exception -ilmoitukset ja
tarkista `@license Enterprise`-tiedostot erikseen. Twentyn omat suomi- ja
englanninkieliset käännökset sekä itsehostausvaihtoehdot eivät käännä koko
Panmentis-käyttöliittymää.
