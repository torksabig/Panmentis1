# Ossi customer CRM model

This is the Panmentis configuration contract for the first Ossi release. The
runtime definitions are in `apps/web/src/features/crm/ossi-config.ts`.

## First-release records

Use Macro's native Companies, Contacts, CRM properties, pipelines, discussions,
tasks, email history, and database views. Do not create a second parallel
customer record type.

### Company properties

| Property | Type | Purpose |
| --- | --- | --- |
| Segmentti | Select | Targeting and reporting |
| Kipupisteet | Text | Customer problems and needs |
| Prioriteetti | Select | Sales focus |
| Lähde | Select | Acquisition source |
| Seuraava tehtävä | Text | Next concrete action |
| Seuraava seuranta | Date | Follow-up deadline |
| Omistaja | Person | Relationship owner |
| Lähde-URL | URL | Prospecting/research source |

## Pipeline

The initial sales pipeline is:

`Uusi liidi → Kvalifioitu → Tarve kartoitettu → Tarjous / pilotti → Voitettu`

`Hävitty / ei ajankohtainen` is the terminal lost path. Open stages receive
follow-up tasks; terminal stages do not.

## Follow-up policy

- New leads receive a task due in two business days.
- Overdue open records appear in the overdue report and notify the owner.
- Open records without activity for 14 days receive a review task.
- Proposal/pilot records receive a five-business-day review task.
- No routine sends an email automatically.

The follow-up runner is exposed at
`POST /api/ossi/v1/automation/follow-ups/run`. Generated tasks carry a rule key
and can be safely run repeatedly; production scheduling should call this
endpoint from the internal worker or scheduled job.

## Roles

- Admin: CRM configuration, access management, and email approval.
- Sales: customer and pipeline editing, task creation, and explicit follow-up
  email approval in the current internal MVP.
- Member: permitted customer reading, discussions, and task creation.

## Reports

Create saved views for Myyntiputki, Myöhästyneet seurannat, Passiiviset avoimet
asiakkaat, and Lähteen tehokkuus.

## Notion migration

Import the existing Notion export into native Company and Contact records. Keep
the source URL and original source value. Reject or quarantine rows without a
company name; do not silently create duplicates. Preserve the original Notion
page ID in the migration log.

The Ossi importer accepts both a flat Notion CSV export and page JSON with a
`properties` object. Common Finnish and English headers are mapped to `Yritys`,
`Alue`, `Segmentti`, `Yhteyshenkilö`, `Kipupisteet`, `Lähde`, and follow-up
fields. The Macro import action shows the preview result first; only accepted
rows are sent to the batch endpoint.

## Agent and email policy

Ossi agents summarize from linked records and cite the source record. They may
create tasks and save email drafts. Outbound email always remains a draft until
an authorized human explicitly approves sending.
