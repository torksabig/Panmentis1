from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path('/Users/teodor/Documents/ChatGPT/Aether Applied')
OUTPUT = ROOT / 'output/startup-benefits/Post-pre-seed-benefits-acquisition-paper.docx'
document = Document()
section = document.sections[0]
section.page_width = Cm(21)
section.page_height = Cm(29.7)
section.top_margin = Cm(1.8)
section.bottom_margin = Cm(1.7)
section.left_margin = Cm(1.9)
section.right_margin = Cm(1.9)
section.header_distance = Cm(0.8)
section.footer_distance = Cm(0.8)
normal = document.styles['Normal']
normal.font.name = 'Calibri'
normal.font.size = Pt(10)
normal.paragraph_format.space_after = Pt(5)
normal.paragraph_format.line_spacing = 1.02
for style_name, size in [('Title', 25), ('Heading 1', 19), ('Heading 2', 12)]:
    style = document.styles[style_name]
    style.font.name = 'Calibri'
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor.from_string('000000')
    style.paragraph_format.space_before = Pt(10)
    style.paragraph_format.space_after = Pt(6)
header = section.header.paragraphs[0]
header.text = 'AETHER APPLIED  |  FUNDING AND STARTUP BENEFITS'
header.style = document.styles['Caption']
footer = section.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
footer.add_run('Research checked 31 October 2026  |  ')
field = OxmlElement('w:fldSimple')
field.set(qn('w:instr'), 'PAGE')
footer._p.append(field)
for run in footer.runs:
    run.font.size = Pt(8)


def paragraph(text, style=None):
    return document.add_paragraph(text, style)


def heading(text, level=2):
    document.add_heading(text, level)


def bullets(items):
    for item in items:
        paragraph(item, 'List Bullet')


def steps(items):
    for index, item in enumerate(items, 1):
        paragraph(f'{index}. {item}')


def table(headers, rows, widths):
    result = document.add_table(rows=1, cols=len(headers))
    result.style = 'Light Shading Accent 1'
    result.autofit = False
    for cell, text, width in zip(result.rows[0].cells, headers, widths):
        cell.text = text
        cell.width = Cm(width)
    repeat = OxmlElement('w:tblHeader')
    result.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        cells = result.add_row().cells
        for cell, text, width in zip(cells, row, widths):
            cell.text = text
            cell.width = Cm(width)
    for row in result.rows:
        no_split = OxmlElement('w:cantSplit')
        row._tr.get_or_add_trPr().append(no_split)
        for cell in row.cells:
            for item in cell.paragraphs:
                item.paragraph_format.space_after = Pt(4)
                item.paragraph_format.space_before = Pt(3)
                for run in item.runs:
                    run.font.size = Pt(9.5)
    return result


def page(title):
    document.add_page_break()
    heading(title, 1)


def link(label, url):
    item = paragraph(label)
    item.paragraph_format.space_after = Pt(1)
    for run in item.runs:
        run.font.size = Pt(9)
    item = paragraph('')
    item.paragraph_format.space_after = Pt(3)
    relationship = document.part.relate_to(
        url, 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink', is_external=True
    )
    hyperlink = OxmlElement('w:hyperlink')
    hyperlink.set(qn('r:id'), relationship)
    run = OxmlElement('w:r')
    properties = OxmlElement('w:rPr')
    size = OxmlElement('w:sz')
    size.set(qn('w:val'), '17')
    properties.append(size)
    color = OxmlElement('w:color')
    color.set(qn('w:val'), '245A81')
    properties.append(color)
    run.append(properties)
    text = OxmlElement('w:t')
    text.text = url
    run.append(text)
    hyperlink.append(run)
    item._p.append(hyperlink)


document.add_heading('Startup benefits after pre-seed', 0)
paragraph('Program shortlist and acquisition steps for Aether Applied', 'Subtitle')
paragraph('Decision paper • 31 October 2026')
heading('Recommendation')
paragraph('Start with existing investor benefits and free applications. Use paid memberships only after the operator confirms, in writing, that our legal entity qualifies for a specific useful offer. A membership buys community or deal access, not guaranteed vendor approval or transferable credits.')
heading('Scope and assumptions')
paragraph('“Paif” is interpreted as paid memberships that we can join after pre-seed. This paper assumes a Finnish, for-profit AI product startup. Incorporation date, investors, funding amount, existing cloud credits and previous Business Finland (BF) decisions are not verified. No application, membership purchase or account change has been made.')
table(['Program', 'Price or route', 'Recommended action'], [
    ('Existing investor or accelerator', 'Portfolio benefit request', 'First priority. Ask for all six vendor routes; eligibility depends on actual partner status.'),
    ('Maria 01 Digital [1]', '€100/month + VAT', 'Best local paid enquiry. Confirm exact vendor perks and Digital entitlement before joining.'),
    ('Secret [2–5]', '$149 advertised; annual plan to verify at checkout', 'Conditional shortlist. Confirm redemption and partner billing terms before purchase.'),
    ('FounderPass [6–7]', 'Free Basic; Premium $99/year promotion', 'Try free AWS partner assessment first. Premium is not needed for that listed offer.'),
    ('NVIDIA Inception [9]', 'Free, selective application', 'Apply if we genuinely build an AI product; request current partner offers after acceptance.'),
    ('Startup Grind [8] and F6S [10]', 'Application / deal-directory routes', 'Secondary enquiries. Startup Grind price unverified; F6S AWS redemption not live-verified.')
], [4.0, 4.5, 8.7])
heading('What changes after pre-seed')
paragraph('Institutional investment may unlock funded tiers. A grant, founder cash or angel investment is not automatically equivalent to qualifying VC backing. Keep each vendor’s definition separate. BF history matters especially for Sprint; it does not automatically disqualify every commercial cloud offer.')

page('Paid memberships worth evaluating')
heading('Maria 01 Digital')
paragraph('The Digital membership lists partner perks, community and member events for €100/month + VAT. It targets scalable, globally ambitious startups with an MVP or close to one and sufficient runway. Specific AWS, Google, Microsoft, Cloudflare, Claude and OpenAI referral entitlements were not publicly verified. [1]')
steps([
    'Book the startup membership meeting through maria.io/startups or contact milja@maria.io. Present our product, legal entity, stage and runway.',
    'Request the current perk catalogue, provider names, available packages and confirmation that Digital members qualify.',
    'Ask for minimum term, cancellation terms and whether our existing accounts and credit history are accepted.',
    'Join only if a confirmed benefit or the community value justifies the fee. Obtain the legitimate referral instructions from the member desk.'
])
paragraph('Planning cost: €300 + VAT for three months, if the contract permits that duration. Do not assume the cheaper Fresh membership carries identical perks.')
heading('Secret')
paragraph('Pricing search results advertise $149; verify the annual term and checkout price. Its AWS page advertises up to $100K credits or 20–50% monthly savings through a partner, with $100+/month AWS spend. Its Google and Cloudflare deal pages advertise offers, not guaranteed eligibility. An AWS Activate Org ID route was not verified. [2–5]')
steps([
    'Create a free account and send our entity, funding stage, cloud spend and prior credits to support@joinsecret.com before upgrading.',
    'Request the exact qualifying offer and identify the partner. Clarify whether it is native startup credits or reseller/group billing.',
    'Get account ownership, eligible services, minimum spend, contract and cancellation terms in writing. Pay only when the confirmed saving exceeds the fee.',
    'Redeem through the offer’s official instructions, complete vendor screening and verify the award in the billing console.'
])
heading('FounderPass')
paragraph('Basic is free; Premium lists a $99/year promotion, and lifetime membership lists $499. The AWS partner offer is available to free members and advertises $25K–$100K, dependent on prior credits and spend. It requires a partner assessment, not a published promo code. [6–7]')
steps([
    'Join Basic, open the AWS offer, submit the short form and attend the partner assessment.',
    'Apply the same billing and ownership checks as Secret. Ask whether any actual Activate Org ID is supplied.',
    'Upgrade only for a separately confirmed Premium offer. Avoid lifetime purchase until repeatable value is demonstrated.'
])

page('Which credentials these routes actually unlock')
paragraph('Use this matrix to avoid buying a general membership under the mistaken impression that it supplies all investor-only credentials. “Unverified” means no public proof found, not that the operator definitely lacks the benefit.')
table(['Target', 'Best evidenced route', 'Paid membership evidence'], [
    ('AWS Provider Org ID', 'An actual AWS Activate Provider with which we are affiliated', 'Secret and FounderPass advertise partner AWS benefits; neither publicly confirms the native Org ID mechanism in the inspected offer.'),
    ('Google referral', 'Qualifying investor / accelerator; direct Cloud Program application also exists', 'Secret lists Google Cloud. Membership does not replace institutional-equity or AI eligibility requirements.'),
    ('Microsoft Investor Network code', 'Investor / accelerator that belongs to Microsoft’s specific network', 'No named paid shortlist program verified as a source of this code.'),
    ('Cloudflare affiliation', 'Funding from a Cloudflare-affiliated partner for funded tiers', 'Secret lists an offer. Paying for membership is not evidence of being funded by an affiliated partner.'),
    ('Claude API offer', 'VC in Anthropic’s partner network', 'No paid membership route verified. General cohort currently closed.'),
    ('OpenAI API offer', 'Eligible OpenAI VC partner', 'No paid membership route or universal credit amount verified.')
], [3.4, 6.1, 7.7])
heading('Free and application-based ecosystem routes')
bullets([
    'NVIDIA Inception: free AI startup program with technical support, preferred pricing and partner cloud offers. Apply through the official page; describe the product and AI workload accurately. Once accepted, request the member offer list. No universal credit amount or six-vendor referral bundle is established. [9]',
    'Startup Grind: submit the startup membership application for community, investor introductions and partner perks. Obtain a price quote and an exact benefit list. Neither a current membership price nor the requested vendor credentials was verified publicly. [8]',
    'F6S: the software directory is indexed with a $5K AWS offer. Live access returned an error during research, so treat this as an enquiry lead, not a usable award. Check the actual deal, fee and eligibility before relying on it. [10]'
])
heading('Investor request package')
paragraph('Send one request to every existing investor’s platform or portfolio-support team. Ask for AWS Org ID plus package size; Google referral instructions; Microsoft’s 10-character code; Cloudflare partner confirmation; Anthropic’s VC claim link; and OpenAI’s portfolio redemption instructions. Request expiry, prior-credit restrictions and eligible billing entities for each.')
paragraph('An investor network operated by a coworking community is not necessarily Microsoft’s Investor Network. Never buy shared codes, claim an affiliation we do not have, or surrender cloud root credentials to a benefits broker.')

page('Acquire AWS, Google and Microsoft benefits')
heading('AWS Activate')
paragraph('Official ceilings are up to $5K for the self-funded Founders route and up to $200K for qualifying Portfolio startups with an Activate Provider Org ID. A provider’s actual package can be smaller. Past credits affect the award; “up to” is not a commitment. [11–12]')
steps([
    'Collect incorporation date, website, business-domain email, funding evidence, AWS account ID and prior Activate awards.',
    'Ask an existing qualifying provider for its Org ID and the exact package. If none exists, assess the direct Founders route; do not misclassify a funded company.',
    'Submit the official Activate application using matching company details and disclose previous credits.',
    'After approval, record amount, eligible services and expiry from AWS billing. Test the intended Bedrock usage before moving production workloads.'
])
paragraph('Activate can cover eligible third-party model usage through Amazon Bedrock. This is an AWS billing benefit, not direct Claude/OpenAI Console credit. Confirm the exact model and service eligibility. [12]')
heading('Google for Startups Cloud Program')
paragraph('Scale targets qualifying early-stage funded startups; AI-first startups may receive up to $350K over two years. The AI structure is year one: 100% coverage up to $250K; year two: 20% of eligible spend, up to $100K. Reaching the year-two ceiling therefore requires $500K eligible spend. Institutional-equity and prior-credit restrictions apply. [13–14]')
steps([
    'Prepare Cloud Billing account ID, company age, investor and round evidence, prior Google credits, and a clear AI-product description.',
    'Request a referral from the investor or accelerator if available; otherwise use the official application. A referral is not a substitute for eligibility.',
    'Disclose funding type accurately. Ask Google whether the round and investor meet its institutional-equity definition.',
    'After acceptance, activate the assigned billing account and inspect service exclusions, year-two matching and additional startup perks.'
])
paragraph('Do not budget third-party model inference against general Google Cloud credits without explicit confirmation. Also inspect the separate approved-member perks catalogue. [15]')
heading('Microsoft for Startups')
paragraph('Apply directly; an investor code is optional. The application accepts a 10-character referral from an investor, VC or accelerator in Microsoft’s Investor Network. Enhanced packages can reach $200K, subject to qualifying offer and approval; the headline amount is not immediate unrestricted credit. [16–17]')
steps([
    'Ask the actual investor for its code and package terms. If unavailable, select “Continue without a code”.',
    'Complete personal and business verification with registered company name and address matching legal documents.',
    'Activate the approved Azure subscription and record the credit balance, release conditions, expiry and service exclusions.'
])

page('Acquire Cloudflare and model-provider offers')
heading('Cloudflare for Startups')
paragraph('The public tiers are $10K for the bootstrapped/self-funded entry tier under $1M raised; $100K below $5M with affiliated-partner funding; and $350K at $5M+ with affiliated-partner funding. Other screening includes company age, recent funding, technology product, live website and first-time participation. Benefits last up to one year. Product caps apply; this is not $350K of unrestricted AI inference. [18]')
steps([
    'Ask our actual funder whether it is an affiliated Cloudflare partner, and obtain the application instructions.',
    'Prepare round date, amount, incorporation date, company website, social presence and business-domain email.',
    'Apply with the truthful affiliation. If no partner exists, ask Cloudflare which route applies rather than assuming that a paid deal membership is sufficient.',
    'Before acceptance, confirm Workers AI, R2 and AI Gateway treatment, then map our forecast to the eligible products.',
    'Record dashboard activation date and set an internal expiry reminder. Keep the post-credit operating cost in the runway model.'
])
heading('Claude for Startups')
paragraph('The general cohort is full and new applications are closed as checked on 31 October 2026. The official FAQ separately says startups backed by a VC in Anthropic’s partner network may receive up to $100K additional API credits, claimed through the VC. Credits apply to the first-party Claude API, not AWS, Google Cloud or Azure. [19–20]')
steps([
    'Ask the investor whether it belongs to Anthropic’s partner network and whether portfolio claims remain available while the general cohort is closed.',
    'Request the official claim route, account requirements, prior-credit restrictions and expiry. Do not forecast an award until eligibility is confirmed.',
    'If no qualifying route exists, subscribe to the program newsletter for reopening; use an approved cloud benefit for eligible hosted Claude usage where appropriate.',
    'Verify the award in Claude Console. Do not treat ChatGPT-style subscriptions or Claude seats as interchangeable with API credit.'
])
heading('OpenAI for startups')
paragraph('The official startup page identifies credits and technical/GTM support through eligible VC partners. It publishes no universal credit ceiling on the inspected page. A paid founder membership is not verified as an alternative to VC qualification. [21]')
steps([
    'Ask the investor’s portfolio-support team for its current OpenAI benefit and official redemption instructions.',
    'Confirm our organization, round and prior API credits qualify; request the written amount, eligible products and expiry.',
    'Redeem into the correct OpenAI organization and verify billing. Keep direct API credits separate from ChatGPT seats and cloud-hosted model charges.'
])
heading('Commercial checkpoint')
paragraph('Use one primary infrastructure platform unless our product already needs several. Multiple approved awards may coexist, but credits are not portable cash and do not stack onto the same charge. Do not migrate just to maximise an advertised total.')

page('Previous Business Finland funding is the key gate')
paragraph('Our BF history has not been checked. Retrieve the decisions before treating Sprint as available. The current call began on 1 September 2026; the earlier call ending in August is not the application route. [22]')
heading('Sprint eligibility summary')
paragraph('Sprint offers €75K–€100K at 75% of eligible costs. It requires at least €50K qualifying equity financing and a committed two-person-equivalent team working in Finland, including one full-time person. Under-five-year applicants are blocked by previous Sprint, Tempo/ESA-BIC equivalent, BF R&D, Young Innovative Companies or Deep Tech Accelerator awards. Those awards for the same solution in another company or group also matter. For companies aged five years or more, prior BF funding need not block a genuinely new solution and innovation-led change of direction; payment is after completion. De minimis limits and general funding obstacles still apply. [22]')
heading('Audit before applying')
bullets([
    'Founder + accountant: export every BF decision, including prior entities and related companies. Record program, date, decision number, recipient, solution, aid basis and amount.',
    'Founder: map the proposed product to earlier funded work. Explain what is genuinely new; a new company name or incorporation does not prove a new solution.',
    'Accountant: reconcile de minimis declarations, group/control relationships, outstanding obligations and other aid. Identify the applicable rolling aid window and remaining capacity.',
    'Finance lead: evidence the closed round, SVOP/share capital or qualifying capital loan, bank position and project co-financing. A public grant is not automatically qualifying investor equity.',
    'Founder: send the history and project scope to BF for written screening before committing the project budget. Ask specifically which prior decisions create an obstacle.'
])
heading('If Sprint is blocked')
paragraph('Assess BF research, development and piloting for a new, ambitious international-growth project. Industrial research grants are generally 50% of eligible costs; development/piloting usually uses a loan covering 50%, or up to 70% where justified. A loan is repayable financing, not a grant. Previous BF funding is not a blanket ban on all later projects. [23–24]')
heading('Acquisition sequence')
steps([
    'Book a My Business Finland expert discussion with a one-page product and R&D plan plus the funding-history ledger.',
    'Ask whether Sprint or R&D is the correct route, the earliest eligible start date, permitted commitments and eligible cost categories.',
    'Obtain the appropriate Suomi.fi corporate-funding authorisation, prepare the application and submit before starting costs that must await submission.',
    'Maintain a separate project cost ledger. Record cloud credits and discounts so only the applicable actual eligible cost is claimed. Ask BF/accountant how to classify each benefit; do not assume every commercial perk is public aid.'
])
paragraph('Suggested screening question: “Our prior awards are attached. Does the proposed project qualify for Sprint under the company-age and same-solution rules? If not, which R&D funding form is suitable, and how should vendor credits be reflected in eligible project costs?”')

page('Thirty-day acquisition plan')
table(['Timing', 'Owner', 'Output'], [
    ('Days 1–3', 'Founder + accountant', 'Eligibility pack: entity, age, cap table, round proof, website, account IDs, previous credits and BF decision history.'),
    ('Days 3–7', 'Founder / investor relations', 'One benefits request to existing investors; enquiry to Maria 01; free FounderPass assessment; NVIDIA application if suitable.'),
    ('Days 7–14', 'Founder + technical lead', 'Submit qualified direct vendor applications. Obtain written paid-membership and reseller terms. Hold BF screening discussion.'),
    ('Days 14–21', 'Technical lead + finance', 'Validate approved balances and eligible services with a small real workload. Update post-expiry costs and reject poor-value memberships.'),
    ('Days 21–30', 'Finance + founder', 'Finalise the BF route, eligible budget and application. Keep the benefits ledger current and track unresolved applications.')
], [2.7, 4.0, 10.5])
heading('Purchase gate and value model')
paragraph('Do not buy both Secret and FounderPass merely to chase the same AWS headline. Require: named partner; written eligibility; exact benefit; expiry; included services; prior-credit rules; billing control; minimum spend; cancellation terms; and any required migration. Start with free enquiries.')
paragraph('Realised value = avoided spend we would otherwise incur before expiry − membership fees − migration/integration costs − required extra spending. Do not add USD ceilings to EUR grant cash or book unused credits as runway.')
paragraph('Example: an approved $100K award covering only $1K/month of our actual workload for 12 months saves at most $12K, before exclusions and implementation costs. A €100/month membership paid for three months costs €300 + VAT; its value must be assessed against a confirmed saving or justified community benefit, not the maximum advertised credit.')
heading('Outreach template for a paid operator')
paragraph('Subject: Pre-seed startup benefits eligibility before membership purchase')
paragraph('We are a Finnish AI product startup evaluating membership after pre-seed. Please confirm which offers our legal entity can redeem, considering our funding and previous cloud credits. Specifically: AWS Activate Org ID and package versus reseller billing; Google referral; Microsoft Investor Network code; Cloudflare affiliated-funding qualification; and direct Claude/OpenAI API offers. Please provide eligible services, expiry, member-tier restrictions, fees and cancellation terms. We will share the relevant company and account details securely after initial screening.')
heading('Benefits ledger')
paragraph('Track: vendor • route/operator • application date/status • billing entity/account • prior award • approved balance • eligible products • activation/expiry • forecast eligible spend • actual saving • membership cost • renewal owner. Store referral codes privately, not in this paper.')
heading('Decision to make next')
paragraph('Confirm the legal entity and incorporation date, pre-seed amount/date and investors, prior cloud awards, and all BF decisions. These facts determine whether the recommended routes are actually available; the paper is a researched shortlist, not a finding that Aether Applied qualifies.')

page('Accelerators that fit Building Brain')
paragraph('Additional research: 31 October 2026. The French program you recalled is likely Pioneers (thepioneer.vc), but the name is not conclusively identified. STATION F’s F/ai is the clearest French route connecting all six providers you named. Neither is simply a paid credits subscription.')
heading('Company-specific screening basis')
paragraph('Aether Applied’s Building Brain is described in the internal competitive analysis as a Finland-first predictive decision layer combining BMS data, thermal behaviour, weather, occupancy and tariffs. The proposed product forecasts and simulates building-energy actions without replacing the BMS. This supports AI, climate/energy, proptech and B2B program fit; it does not establish a commercial MVP, revenue, savings or customer traction. Internal source: municipal-building-energy-research/outputs/bms-ai-competitive-analysis-2026-10-29.md.')
table(['Priority / route', 'Fit for Aether Applied', 'Acquisition gate'], [
    ('1 • Aalto Business Generator', 'Strong local energy / sustainable-living and technical-product fit.', 'Finnish entity under 3 years, MVP/PoC and 2 full-time employees; next intake January, date to confirm. [31]'),
    ('2 • Maria 01', 'Local ecosystem and benefits route already covered in this paper.', 'Confirm membership and named vendor offers before paying; no assumed universal codes. [1]'),
    ('3 • STATION F F/ai', 'Strong if proprietary AI and commercial traction; all six named providers are partners.', 'Recommendation-only; selected European hybrid teams accepted. Admission and credit entitlements are separate checks. [26–27]'),
    ('4 • SWG Sustainability', 'Strong B2B building-energy / emissions theme after MVP and first revenue.', 'Full-time team, MVP, revenue and acceptance of convertible financing / Bilbao attendance. [34]'),
    ('5 • Kiuas', 'Useful while validating buyer, pain point and MVP; weaker after substantial traction.', 'Idea-stage fit discussion; free validation sprint, not a seed accelerator. [33]'),
    ('6 • Plug and Play', 'Promising corporate-pilot route for building decarbonisation and asset efficiency.', 'Enquiry shortlist only: identify an active European Energy / Real Estate cohort and its terms. [35–37]'),
    ('7 • Pioneers Paris', 'Technical AI fit, but founder-formation model may conflict with an existing funded team.', 'Confirm existing Finnish company eligibility; 5 November deadline; selected teams exchange equity for investment. [25]')
], [4.0, 5.7, 7.5])
heading('What is not established')
paragraph('No accelerator reviewed guarantees Aether Applied an AWS Org ID, Google referral, Microsoft code, Cloudflare approved affiliation, or direct Claude/OpenAI credit award. A partner logo is not proof of a redeemable offer. No advertised bundle should be added to the company’s available funding until approval, billing scope and expiry are documented.')

page('Finnish accelerator acquisition routes')
heading('Aalto Business Generator • strongest local candidate')
paragraph('The current Aalto page, updated 28 October 2026, targets research-based/deep-tech and Tech for Sustainability startups, including energy and living. It requires a Finnish business ID under three years old, a scalable business, MVP/PoC, technical and business founding capability, and two full-time employees. Membership runs 12 months and can be renewed up to three years. Autumn applications have ended; the next application period is January. [31]')
paragraph('Published monthly prices: virtual €150 + VAT; hotspot from €200 + VAT; office from €280 + VAT. No ownership is taken. A success fee of approximately 1% of annual turnover is capped at €6,000 + VAT over the program term. The virtual route therefore costs €1,800 + VAT for 12 months, before any success fee. Clarify the contractual calculation and termination provisions. Cloud/AI partner services are mentioned, but specific codes, amounts and eligible membership tiers are unverified. [31]')
steps([
    'Email startupcenter@aalto.fi with a one-page Building Brain brief, Finnish entity age, staffing, MVP evidence and pilot plan. Ask for January intake dates and whether the two full-time employee criterion is met by the current team.',
    'Ask for the current cloud/AI benefit catalogue, virtual-member eligibility, precise success-fee contract and carry-over access to Helsinki building-energy pilots.',
    'Prepare a demo, architecture, evidence of technical differentiation, international buyer thesis and a pilot measurement plan; apply through the current Aalto program page when intake opens.',
    'Compare expected support and actual redeemable savings against membership and contingent fees. Sign only after eligibility and benefit scope are confirmed; redeem offers through the approved member route.'
])
heading('Urban Tech Helsinki • use its successor, not an old offer')
paragraph('Urban Tech Helsinki says it merged into Aalto Business Generator at the beginning of 2026. Do not apply on the assumption that its historic free incubator or Maria 01 desk offer is still available. Ask Aalto which urban-energy testbed and ecosystem relationships continue under the current paid terms. [32]')
heading('Kiuas • free validation, conditional stage fit')
paragraph('Kiuas now describes a founder collective offering four-week Validation Sprints to idea-stage teams, remotely or in Otaniemi, with no fees or equity. It advertises €500,000+ in credits and tools as an aggregate benefits package, not cash or approved balances. Apply through the website intake and a 30-minute remote fit conversation. [33]')
paragraph('Acquisition: present the unresolved Building Brain buyer hypothesis and interview plan; confirm whether an existing pre-seed-funded team can join; request the live perk catalogue and prior-credit exclusions. Use this route if validation is the actual bottleneck, not solely for credits. Avoid obsolete descriptions of a longer Kiuas accelerator.')

page('French accelerator acquisition routes')
heading('STATION F F/ai • all six partners, not automatic benefits')
paragraph('F/ai’s July 2026 international update names AWS, Google, Microsoft, Cloudflare, Anthropic and OpenAI as partners. It focuses on technically ambitious AI-native startups and rapid commercialisation. Entry is recommendation-only through founders, partners or investors, with selected hybrid teams from European AI hubs now possible. The September 2026 cohort is already underway; the next intake and program price are not verified. [26–27]')
steps([
    'Build a commercial-ready demonstration and evidence pack: building-owner pipeline, pilot access, technical AI differentiation, data rights, evaluation method and credible pricing. Do not portray proposed capabilities as completed traction.',
    'Ask an existing investor, Maria 01 contact or relevant partner for a legitimate F/ai recommendation. First confirm Finnish-company and hybrid-participation eligibility, attendance, next cohort, fees and any investment obligations.',
    'Request a written benefit matrix naming each provider, award ceiling, service scope, prior-award policy, activation deadline and source of the referral/code. Anthropic participation does not establish that a previously closed general intake has reopened.',
    'After acceptance, activate offers through the official partner route and record the actual approved balances. Join for AI commercialisation and access to customers, not assumed six-provider credit stacking.'
])
heading('STATION F Landing Zone • paid residency alternative')
paragraph('The Landing Zone is advertised as a rolling Paris desk route at €269 excluding VAT per desk per month. STATION F documents 210+ resident perks in its HAL2 portal; availability of a particular offer to Landing Zone members is not confirmed. Residency does not automatically admit a company to F/ai. [28–29]')
paragraph('Acquisition: request written Finnish-entity eligibility, minimum term, physical attendance, desk availability and exact perk access before purchase. One desk for 12 months would be €3,228 excluding VAT, travel and accommodation, if a 12-month stay is chosen. Prefer it only with a real French customer-development plan. The help-centre FAQ says Founders Program 2.0 is on pause despite broader marketing suggesting intake; obtain clarification instead of assuming it is open. [30]')
heading('Pioneers Paris • likely recalled program; urgent but conditional')
paragraph('The published six-month founder-building track includes co-founder formation and product/GTM work; selected teams receive €100,000 for 7% equity. The page lists an application deadline of 5 November 2026 and start on 16 November 2026. This is equity investment, not a free grant or paid perks membership. Vendor-credit entitlements are not verified. [25]')
paragraph('Acquisition: before the deadline, ask whether an already incorporated Finnish startup, existing founding team and prior pre-seed investment can participate without a new entity or co-founder reset. If yes and the program supports the company’s strategy, submit the team/product application and request the full investment and attendance terms. Do not give away 7% just to obtain discounts; check the cap table and existing investor consents first.')

page('International accelerator acquisition routes')
heading('Startup Wise Guys Sustainability • post-MVP climate/B2B fit')
paragraph('This program targets B2B software/services reducing CO2, with a Nordic and Eastern European focus but no international geographic restriction stated. Its five-month format is 80% online and 20% in Bilbao, including two to three weeks for at least one founder. Applicants need a working MVP, a team of at least two, initial revenue/MRR and full-time commitment. Building Brain fits thematically only if its energy/emissions proposition can be demonstrated. [34]')
paragraph('The advertised convertible package is up to €120,000: €85,000 cash plus €35,000 program value; possible follow-on up to €250,000 is separate and not guaranteed. Neither component is a non-dilutive grant. The page combines a waitlist with “applications open” messaging, so a live cohort and deadline require confirmation. [34]')
steps([
    'Ask the Sustainability team to confirm next cohort, live application status and whether building-energy optimisation fits its investment thesis.',
    'Submit through the program’s linked application/Dealum route with demo, paid-pilot or revenue evidence, team commitment and a measurable energy/emissions case.',
    'Prepare for pitch, due diligence and selection/bootcamp steps. Request the complete convertible terms: valuation cap, discount, conversion triggers, MFN, program charges and net cash received.',
    'Check existing investor consent, Finnish entity retention and BF project execution obligations. Budget Bilbao travel and request any verified software/cloud offers separately.'
])
heading('Plug and Play • corporate-pilot enquiry, not a verified award')
paragraph('Plug and Play’s official building-decarbonisation and real-estate material matches Building Brain’s monitoring and efficiency use case. Its APAC information describes industry-themed 12-week, stage-agnostic programs with no equity requirement. Those regional terms do not prove identical European pricing or eligibility. A currently open, suitable European cohort has not been verified. [35–37]')
steps([
    'Use the official startup intake to request the European Energy or Real Estate / Smart Cities program lead; explain the Finnish BMS integration and building-owner pilot proposition.',
    'Request the exact active program, geography, stage criteria, cohort dates, attendance and fees/equity terms. Do not rely on the APAC description for a French contract.',
    'Seek a pilot sponsor with a building portfolio and an agreed evaluation protocol. Check data access, integration cost, procurement, pilot payment, IP ownership and exclusivity before participation.',
    'Request any current benefit catalogue, but value the route principally for customer access. Treat it as an enquiry until eligibility and a live application channel are confirmed.'
])
heading('Recommended ordering')
paragraph('Start with Maria 01 and Aalto screening in parallel with the existing investor’s vendor referrals. Use Kiuas if buyer validation is still needed. Seek F/ai only with a convincing technical and commercial pack; assess SWG when MVP and revenue gates are met. Enquire about Plug and Play for building-owner pilots. Pioneers is time-sensitive but lower priority if its founder-formation model does not fit the existing company.')

page('Conditional programs and funding safeguards')
heading('Relevant theme does not override geography or stage')
table(['Program', 'Why relevant', 'Why not in the apply-now shortlist'], [
    ('Microsoft GenAI Studio / Next AI Hub 2027, STATION F [38]', 'GenAI, Microsoft commercialisation and potential energy partners.', 'Targets 15 French startups with post-MVP traction. Published deadline 1 December 2026; January–May 2027. Confirm French subsidiary eligibility before treating the Finnish company as eligible.'),
    ('WILCO One PropTech Smart City / Cleantech Energy [40–41]', 'Building technology and energy; useful only with a French footprint.', 'HQ in Île-de-France and company under 3 years. The S1 2027 PropTech application closed 29 September 2026. Founder loans are not company grants; do not create personal debt for perks.'),
    ('EuraTechnologies acceleration [42]', 'Proptech / greentech and established-product growth.', 'Acceleration requires established revenue and a Hauts-de-France base. Current cost, cohort and Finnish eligibility are unverified.'),
    ('SWG Future Built Assets / Proptech, Saudi Arabia [39]', 'AI for buildings / energy; potentially relevant to later Saudi expansion.', 'Saudi legal entity required or willingness to establish one; MVP, team and revenue gates. Advertised $100,000 equity investment is negotiated, not a grant; attendance obligations need written clarification.')
], [4.3, 4.1, 8.8])
paragraph('The Microsoft challenge advertises free two-seat participation and Azure credits up to $350,000 for its specific program; this is not the generic Investor Network award or an entitlement for Aether Applied. Ask about prior Azure awards and phased service restrictions. [38] The Saudi program’s onsite descriptions differ; plan for at least four weeks only as a provisional budgeting assumption and obtain the binding schedule. [39]')
heading('Previous Business Finland funding: checks before joining')
bullets([
    'Prior BF funding is not proof of eligibility for an accelerator or a blanket ban. Keep all original decision letters and compare the actual project, aid category and obligations.',
    'Before entity relocation, IP transfer, a foreign subsidiary or changing where funded R&D occurs, ask BF whether approval or reporting is required under the specific award. Do not change the company solely to unlock foreign perks.',
    'Private equity/convertible investment, membership discounts, public aid and personal loans are different instruments. Have the accountant classify them; do not assume private perks are automatically de minimis aid.',
    'Do not claim the face value of cloud credits or costs never incurred as BF eligible expenditure. Track actual net costs, project allocation and overlapping public funding under the decision’s rules.'
])
heading('Eligibility-first accelerator enquiry')
paragraph('“We are Aether Applied, a Finnish startup building Building Brain, a predictive BMS-compatible building-energy decision layer. We are assessing your program after pre-seed; our entity age, team, MVP/revenue evidence and prior funding will be supplied for screening. Can an existing Finnish company participate? Please confirm live intake, stage criteria, attendance, fees/equity, BF-relevant entity/IP obligations, and the exact cloud/AI offers available to our membership tier, including prior-credit exclusions. We will not assume partner logos confer codes or credits.”')

page('Sources and verification notes')
paragraph('Primary provider pages checked on 31 October 2026 unless noted. Amounts are advertised ceilings, not awarded balances. Paid prices may change. Numbered references support the relevant sections; operational recommendations are our proposed acquisition process.')
sources = [
    ('Maria 01 startup memberships', 'https://maria.io/startups/'),
    ('Secret pricing; $149 visible in indexed result, checkout term to reconfirm', 'https://www.joinsecret.com/pricing'),
    ('Secret AWS partner offer', 'https://www.joinsecret.com/aws-activate'),
    ('Secret Google Cloud offer', 'https://www.joinsecret.com/google-cloud'),
    ('Secret Cloudflare offer; indexed listing', 'https://www.joinsecret.com/cloudflare'),
    ('FounderPass membership pricing', 'https://www.founderpass.com/'),
    ('FounderPass AWS partner offer', 'https://www.founderpass.com/partners/aws'),
    ('Startup Grind startup membership', 'https://startup.startupgrind.com/'),
    ('NVIDIA Inception', 'https://www.nvidia.com/en-us/startups/'),
    ('F6S software directory; indexed offer only, live redemption unverified', 'https://www.f6s.com/software'),
    ('AWS Activate credit tiers', 'https://aws.amazon.com/startups/credits/'),
    ('AWS Activate application guide', 'https://aws.amazon.com/aws-startups/learn/applying-for-aws-activate-credits-a-step-by-step-guide/'),
    ('Google Cloud startup eligibility and benefits', 'https://cloud.google.com/startup/benefits'),
    ('Google Cloud early-stage credit structure', 'https://cloud.google.com/startup/early-stage'),
    ('Google Cloud startup perks catalogue', 'https://cloud.google.com/startup/perks'),
    ('Microsoft for Startups application and referral code', 'https://learn.microsoft.com/en-us/startups/microsoft-for-startups/application'),
    ('Microsoft Investor Network benefits', 'https://learn.microsoft.com/en-us/startups/investor-network-benefits/benefits'),
    ('Cloudflare startup tiers and terms', 'https://www.cloudflare.com/startups/'),
    ('Claude Startups availability and VC FAQ', 'https://claude.com/programs/startups'),
    ('Claude program update; closure dated 13 October 2026', 'https://claude.com/resources/articles/were-expanding-the-claude-startups-program-to-help-founders-build'),
    ('OpenAI startup VC-partner route', 'https://openai.com/business/why-openai/startups/'),
    ('BF ongoing Sprint call from 1 September 2026', 'https://www.businessfinland.fi/en/services/funding/calls/2026/ongoing-sprint-grant-funding/'),
    ('BF research, development and piloting call', 'https://www.businessfinland.fi/en/services/funding/calls/2026/research-development-and-piloting/'),
    ('BF R&D funding form and research grant', 'https://www.businessfinland.fi/en/services/funding/funding-services/research-and-development-funding/research-and-development-funding/')
]
for index, (label, url) in enumerate(sources, 1):
    link(f'[{index}] {label}', url)

page('Accelerator sources')
paragraph('Official program sources checked 31 October 2026. Cohort notices and current FAQs take precedence over older general marketing. A program’s intake, price or referral entitlement may change; verify in writing before committing.')
accelerator_sources = [
    ('Pioneers program, investment and November intake', 'https://thepioneer.vc/program/'),
    ('F/ai international update and six-provider partnership', 'https://stationf.co/news/fai-international'),
    ('F/ai entry and recommendation route', 'https://stationf.co/news/get-into-f-ai'),
    ('STATION F in-house programs and Landing Zone', 'https://stationf.co/programs/in-house'),
    ('STATION F resident perks / HAL2', 'https://faq.stationf.co/hc/en-us/articles/115003486214-Taking-Advantage-of-Perks'),
    ('STATION F current in-house FAQ; Founders 2.0 pause', 'https://faq.stationf.co/hc/en-us/articles/14706543850130-STATION-F-In-House-Programs'),
    ('Aalto Business Generator; updated 28 October 2026', 'https://www.aalto.fi/en/advancing-entrepreneurship-and-innovations/business-generator-program'),
    ('Urban Tech Helsinki merger into Business Generator', 'https://urbantechhelsinki.fi/'),
    ('Kiuas current collective, Validation Sprints and benefits', 'https://kiuas.com/about'),
    ('Startup Wise Guys Sustainability terms and application', 'https://startupwiseguys.com/growing/sustainability-accelerator-program/'),
    ('Plug and Play APAC regional accelerator description', 'https://www.plugandplayapac.com/about-us'),
    ('Plug and Play building-monitoring / decarbonisation theme', 'https://welcome.plugandplaytechcenter.com/monitoring-decarbonization-in-buildings'),
    ('Plug and Play official startup accelerator intake', 'https://www.plugandplaytechcenter.com/innovation-services/startups/accelerator-programs'),
    ('Microsoft Next AI Hub / GenAI Studio 2027 challenge', 'https://nextaihub-microsoft.agorize.com/fr/challenges/promotion-2027'),
    ('Startup Wise Guys Saudi Future Built Assets / Proptech', 'https://startupwiseguys.com/all-programs/proptech-accelerator-program/'),
    ('WILCO eligibility FAQ', 'https://www.wilco-ambitions.com/startups/faq/'),
    ('WILCO PropTech Smart City S1 2027 intake notice', 'https://candidatures.wilco-ambitions.com/en/applications/proptech-smart-city-s12027'),
    ('EuraTechnologies incubation / acceleration requirements', 'https://www.euratechnologies.com/en/incubation-acceleration-explained')
]
for index, (label, url) in enumerate(accelerator_sources, 25):
    if index == 35:
        page('Accelerator sources • continued')
    link(f'[{index}] {label}', url)

for style in document.styles:
    for border in style.element.xpath('.//w:pBdr'):
        border.getparent().remove(border)
for item in document.paragraphs:
    for border in item._p.xpath('.//w:pBdr'):
        border.getparent().remove(border)
subtitle = document.styles['Subtitle']
subtitle.font.color.rgb = RGBColor.from_string('000000')
document.core_properties.title = 'Startup benefits after pre-seed'
document.core_properties.subject = 'Program shortlist, acquisition steps and prior Business Finland funding checks'
document.core_properties.author = 'Aether Applied'
document.save(OUTPUT)
print(OUTPUT)
