# Panmentis: open-source and team-workspace plan

**Status:** planning baseline, 6 December 2026. This page separates what exists
from what still needs implementation. The root README remains the operational
guide for the current local preview.

**Repository boundary:** this Git repository contains the Python automation
backend. The separate `twenty-main` folder is a source archive of upstream Twenty
and is not part of this Git checkout. This repo now includes a small, read-only
Twenty REST API connector, but no Twenty source code or full CRM integration. If
Twenty code is ever brought
into this repository, retain its upstream AGPLv3 and Twenty Application Exception,
and review files marked `@license Enterprise` separately before redistribution.
The upstream archive already includes English and Finnish (`fi-FI`) app locale
catalogs and Docker Compose/Helm self-hosting assets. Those capabilities belong to
upstream Twenty; they are not currently integrated into this Python app.

## English

Panmentis is intended to run in a workspace controlled by each company. The
company should own its hosting account, domain, user access, data, backups, and
provider credentials. Configuration should be made through documented environment
settings or an administrator interface, not by editing source code or placing
secrets in browser-visible settings.

### Current verified capabilities

- The Company Brain app and worker use a local SQLite database and are documented
  as a single-user, localhost-only preview.
- Demo inference is the default. AWS Bedrock inference can be enabled by configuring
  the model, region, verified per-token prices, and AWS credentials through the
  standard AWS credential chain. The app does not provision AWS resources.
- `infra/cdk` contains an AWS deployment draft using ECS Fargate, RDS PostgreSQL,
  Cognito, and S3. It has not been verified as a secure, working team deployment.
- The current CDK draft starts two app tasks, while the app uses local SQLite and
  does not read the injected `CRM_DATABASE_SECRET`. The app's request guard rejects
  non-local clients, and the Cognito verifier is not connected to the request path.
  The draft therefore cannot currently serve the online workspace it sketches.
- The CDK stack now refuses to synthesize without `ACM_CERTIFICATE_ARN` and always
  configures the public load balancer for HTTPS with HTTP redirected to HTTPS.
- `deploy/laptop` supports a private laptop pilot. It is not public cloud hosting.
- `.env.example` documents several integrations and limits. It does not mean every
  listed integration is enabled, multi-tenant, or suitable for production.
- An optional Twenty REST connector now reads company IDs, names, domains, and
  timestamps, plus the Companies field schema, using a server-side API key. It is
  read-only, capped at 5,000 company records, and does not fetch people or company
  record custom values. A small schema viewer is localized in English and Finnish.
  This is not a finished CRM UI or a deployed online service.
- The repository is public, but there is currently no root `LICENSE` file. Do not
  describe the code as licensed for open-source reuse until a license and included
  assets have been reviewed and the license is published.
- The tracked tree contains application code alongside datasets, generated files,
  PDFs, and media. A first limited scan found no matches for common high-confidence
  credential formats; this is not a full secrets, personal-data, or provenance audit.
- The separate Twenty source archive has its own upstream license terms; those terms
  do not automatically license this Python repository. The optional Panmentis-side
  REST connector does not copy or modify Twenty code.
- The Twenty archive already contains English and Finnish locale catalogs plus
  Docker Compose/Helm self-hosting files; translation completeness and deployment
  still need to be verified for the intended Panmentis setup.

### Release milestones

1. **Open-source release gate:** select a license; review the provenance and license
   of code, data, generated documents, and third-party assets; check the public tree
   for credentials and private customer or employee data; document contribution and
   security-reporting processes. Keep any imported Twenty source and Enterprise
   files within their respective upstream terms.
2. **Organization configuration:** define a supported configuration contract for
   company-owned AWS accounts, Bedrock, database, object storage, identity provider,
   email/calendar/CRM connections, and secrets. Keep providers optional and document
   required permissions, costs, data flow, and unsupported capabilities.
3. **Shared workspace security:** implement employee authentication, tenant
   isolation, role-based access, safe session handling, and an audit trail. Verify
   that one organization cannot read another organization's records.
4. **Online deployment:** make the CDK stack deployable and reproducible; use HTTPS,
   private database networking, managed secrets, durable shared storage, monitored
   backups, restore procedures, upgrades, and rollback. Validate the web and worker
   processes as a single deployment before calling it production-ready.
5. **Finnish and English:** provide language selection and complete translations for
   navigation, forms, errors, dates, and accessibility text. Define a default locale
   and fallback behavior; do not translate user-entered CRM data automatically.
6. **Team onboarding:** document administrator setup, invitations, company
   configuration, data import/export, backup/restore, and offboarding.

### Configuration principles

- Store credentials in the selected cloud's secret manager or the host's protected
  credential chain. Never commit secrets, paste them into prompts, or expose them to
  the browser.
- Keep `demo` mode safe and explicit. Live inference must require an administrator to
  select the exact provider/model and cost limits.
- Provider adapters must have narrow permissions, explicit enablement, timeouts,
  audit events, and documented data sent to third parties.
- Do not enable external writes or outbound email until tenant permissions and
  approval controls are implemented and documented.
- Treat local laptop hosting, a single-tenant cloud deployment, and a multi-tenant
  service as different security and operations profiles.

### Tracked work

Implementation is tracked by [issue #1: open, configurable team workspace](https://github.com/torksabig/Panmentis1/issues/1)
and [issue #3: authenticated, persistent AWS workspace](https://github.com/torksabig/Panmentis1/issues/3).
Work should proceed in reviewable pull requests, starting with the license and
public-data review, then the deployment and tenant-security gates above.

## Suomeksi

Panmentis on tarkoitus ottaa käyttöön kunkin yrityksen omassa hallitussa
työympäristössä. Yrityksen tulee hallita hosting-tiliä, verkkotunnusta,
käyttöoikeuksia, dataa, varmuuskopioita ja palvelutunnuksia. Asetukset tehdään
dokumentoiduilla ympäristömuuttujilla tai ylläpitonäkymässä, ei muokkaamalla
lähdekoodia tai näyttämällä salaisuuksia selaimessa.

**Repositorion rajaus:** tämä Git-repositorio sisältää Python-automaatiotaustan,
ei Twenty CRM:n lähdekoodia. Erillinen `twenty-main`-kansio sisältää upstream
Twentyn lähdearkiston, jota ei ole tässä Git-checkoutissa.
Repositoriossa on nyt pieni, vain lukeva Twenty REST API -liitin, mutta ei Twenty-
lähdekoodia eikä täyttä CRM-integraatiota.
Twenty-koodin tuominen edellyttäisi AGPLv3- ja Twenty Application Exception -ehtojen
säilyttämistä sekä `@license Enterprise`-tiedostojen erillistä tarkistusta.
Upstream-Twenty sisältää jo englannin ja suomen (`fi-FI`) kielikatalogit sekä
Docker Compose- ja Helm-itsehostausaineistot. Kielikatalogeja ja hosting-paketteja
ei ole kopioitu tähän Python-sovellukseen.

### Nykytila

- Company Brain ja taustatyöntekijä käyttävät paikallista SQLite-tietokantaa.
  Nykyinen versio on dokumentoitu yhden käyttäjän paikalliseksi esikatseluksi.
- Demo-tila on oletus. AWS Bedrockin voi ottaa käyttöön määrittämällä mallin,
  alueen, varmennetut token-hinnat ja AWS-tunnukset AWS:n tavallisen
  tunnistetietoketjun kautta. Sovellus ei luo AWS-resursseja.
- `infra/cdk` sisältää AWS-julkaisuluonnoksen (ECS Fargate, RDS PostgreSQL,
  Cognito ja S3). Toimivaa ja turvallista tiimijulkaisua ei ole varmennettu.
- Nykyinen CDK-luonnos käynnistää kaksi sovellusinstanssia, vaikka sovellus käyttää
  paikallista SQLite-tietokantaa eikä lue sille annettua `CRM_DATABASE_SECRET`-
  salaisuutta. Sovelluksen pyyntötarkistus estää etäkäytön eikä Cognito-tarkistin
  ole kytketty pyyntöihin. Luonnos ei siten tällä hetkellä palvele siinä hahmoteltua
  verkkotyötilaa.
- CDK-pino ei nyt synny ilman `ACM_CERTIFICATE_ARN`-asetusta. Julkinen
  kuormantasaaja käyttää HTTPS-yhteyttä ja ohjaa HTTP-liikenteen HTTPS:ään.
- `deploy/laptop` mahdollistaa yksityisen kannettavan tietokoneen pilotin, ei
  julkista pilvipalvelua.
- Valinnainen Twenty REST -liitin lukee yrityksen tunnisteen, nimen, verkkotunnuksen,
  aikaleimat ja Companies-kenttärakenteen palvelimen API-avaimella. Se on vain lukeva,
  rajattu 5 000 yritystietueeseen eikä lue henkilöitä tai yritystietueiden omien
  kenttien arvoja. Kenttänäkymän käyttöliittymä on suomeksi ja englanniksi. Tämä ei
  ole valmis CRM-käyttöliittymä tai verkkoon julkaistu palvelu.
- Julkinen GitHub-repositorio ei sisällä juuritason `LICENSE`-tiedostoa.
  Koodia ei pidä kuvata uudelleenkäytettäväksi avoimen lähdekoodin lisenssillä,
  ennen kuin lisenssi ja mukana olevat aineistot on tarkistettu ja lisenssi lisätty.
- Seurattu sisältö sisältää sovelluskoodin lisäksi aineistoja, luotuja tiedostoja,
  PDF-tiedostoja ja mediaa. Ensimmäinen rajattu tarkistus ei löytänyt yleisiä,
  korkean varmuuden tunnistemalleja, mutta tämä ei ole kattava salaisuuksien,
  henkilötietojen tai tiedostojen alkuperän tarkastus.
- Erillisen Twenty-lähdearkiston lisenssiehdot eivät automaattisesti kata tätä
  Python-repositoriota. Valinnainen REST-liitin ei kopioi eikä muokkaa Twenty-koodia.
- Twenty-lähdearkistossa ovat jo englannin ja suomen kielikatalogit sekä Docker
  Compose- ja Helm-itsehostausaineistot; niiden kattavuus ja julkaisu on vielä
  tarkistettava Panmentiksen käyttötapaa varten.

### Julkaisun työvaiheet

1. **Avoimen lähdekoodin julkaisuehdot:** valitse lisenssi; tarkista koodin,
   datan, luotujen dokumenttien ja kolmannen osapuolen aineistojen alkuperä ja
   lisenssit; tarkista julkisesta repositoriosta tunnukset ja yksityiset asiakas-
   tai työntekijätiedot; dokumentoi osallistumis- ja tietoturvailmoitukset.
2. **Yrityskohtaiset asetukset:** määritä tuetut asetukset yrityksen AWS-tilille,
   Bedrockille, tietokannalle, tiedostotallennukselle, tunnistautumiselle ja
   sähköposti-, kalenteri- ja CRM-yhteyksille. Dokumentoi käyttöoikeudet,
   kustannukset, tietovirrat ja rajaukset.
3. **Jaetun työtilan suojaus:** toteuta työntekijöiden tunnistautuminen,
   organisaatioiden datan eristys, roolit, istuntojen suojaus ja auditointiloki.
   Varmista, ettei organisaatio pääse toisen tietoihin.
4. **Verkkojulkaisu:** viimeistele ja varmista CDK-julkaisu, HTTPS, yksityinen
   tietokantaverkko, salaisuuksien hallinta, jaettu tallennus, valvotut
   varmuuskopiot sekä palautus-, päivitys- ja peruutusohjeet. Testaa web- ja
   worker-prosessit yhdessä ennen tuotantovalmiudesta kertomista.
5. **Suomi ja englanti:** lisää kielen valinta ja täydet käyttöliittymäkäännökset
   valikoihin, lomakkeisiin, virheisiin, päivämääriin ja saavutettavuusteksteihin.
   Määritä oletuskieli ja varakäytös; älä käännä CRM:n käyttäjäsisältöä automaattisesti.
6. **Tiimin käyttöönotto:** dokumentoi ylläpitäjän asetukset, kutsut,
   yritysasetukset, tuonti ja vienti, varmuuskopiointi, palautus ja käyttäjän
   poistaminen.

## How to contribute

Before implementation begins, confirm the repository license and public-data review.
Then split milestones into focused pull requests. Keep deployment claims tied to
evidence from a real environment; do not publish secrets, private CRM exports, or
customer material in examples.
