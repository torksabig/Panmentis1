(() => {
  const copy = {
    en: {
      back: '← Back to workspace', language: 'Language', title: 'Twenty Companies fields',
      intro: 'Inspect the field layout from your connected Twenty workspace. This page only reads metadata.',
      refresh: 'Refresh', name: 'Field name', label: 'Label', type: 'Type', kind: 'Kind',
      options: 'Options', loading: 'Loading fields…', loaded: (count) => `${count} fields loaded.`,
      empty: 'No Companies fields were returned.', standard: 'Standard', custom: 'Custom',
      privacy: 'API keys stay on the Panmentis server. This page does not create or edit Twenty data.',
      missingKey: 'Set TWENTY_API_KEY in the Panmentis server environment.',
      rejectedKey: 'Twenty rejected the API key. Check it in the server environment.',
      permission: 'The API key role cannot read Companies or metadata.',
      offline: 'Could not reach the configured Twenty workspace.',
      unavailable: 'Could not load the Companies schema.'
    },
    'fi-FI': {
      back: '← Takaisin työtilaan', language: 'Kieli', title: 'Twentyn yrityskentät',
      intro: 'Tarkastele yhdistetyn Twenty-työtilan kenttärakennetta. Tämä sivu lukee vain metatietoja.',
      refresh: 'Päivitä', name: 'Kentän nimi', label: 'Näyttönimi', type: 'Tyyppi', kind: 'Luokka',
      options: 'Valinnat', loading: 'Ladataan kenttiä…', loaded: (count) => `${count} kenttää ladattu.`,
      empty: 'Companies-kenttiä ei palautettu.', standard: 'Vakio', custom: 'Oma',
      privacy: 'API-avaimet pysyvät Panmentis-palvelimella. Tämä sivu ei luo eikä muokkaa Twenty-dataa.',
      missingKey: 'Aseta TWENTY_API_KEY Panmentis-palvelimen ympäristöön.',
      rejectedKey: 'Twenty hylkäsi API-avaimen. Tarkista palvelimen asetus.',
      permission: 'API-avaimen roolilla ei ole lukuoikeutta yrityksiin tai metatietoihin.',
      offline: 'Yhteyttä määritettyyn Twenty-työtilaan ei saatu.',
      unavailable: 'Companies-kenttärakennetta ei voitu ladata.'
    }
  };
  const language = document.getElementById('language');
  const status = document.getElementById('status');
  const fieldsBody = document.getElementById('fields');
  let currentLocale = localStorage.getItem('panmentis-locale') === 'fi-FI' ? 'fi-FI' : 'en';

  function localize() {
    const text = copy[currentLocale];
    document.documentElement.lang = currentLocale === 'fi-FI' ? 'fi' : 'en';
    document.title = `${text.title} · Panmentis`;
    for (const [id, value] of Object.entries({
      'back-link': text.back, 'language-label': text.language, 'page-title': text.title,
      intro: text.intro, refresh: text.refresh, 'name-heading': text.name,
      'label-heading': text.label, 'type-heading': text.type, 'kind-heading': text.kind,
      'options-heading': text.options, 'privacy-note': text.privacy
    })) document.getElementById(id).textContent = value;
    language.value = currentLocale;
  }

  function friendlyError(message) {
    const text = copy[currentLocale];
    if (message.includes('TWENTY_API_KEY')) return text.missingKey;
    if (message.includes('rejected the API key')) return text.rejectedKey;
    if (message.includes('role cannot read')) return text.permission;
    if (message.includes('Could not reach')) return text.offline;
    return text.unavailable;
  }

  function addCell(row, value) {
    const cell = document.createElement('td');
    cell.textContent = value == null ? '' : String(value);
    row.append(cell);
  }

  async function loadSchema() {
    const text = copy[currentLocale];
    status.textContent = text.loading;
    fieldsBody.replaceChildren();
    try {
      const response = await fetch(`/api/twenty/company-schema?locale=${encodeURIComponent(currentLocale)}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || text.unavailable);
      const fields = payload.company?.fields || [];
      for (const field of fields) {
        const row = document.createElement('tr');
        addCell(row, field.name);
        addCell(row, field.label);
        addCell(row, field.type);
        addCell(row, field.isSystem ? text.standard : text.custom);
        const options = Array.isArray(field.options)
          ? field.options.map((option) => option.label || option.value || '').join(', ')
          : field.options && typeof field.options === 'object'
            ? JSON.stringify(field.options)
            : '';
        addCell(row, options);
        fieldsBody.append(row);
      }
      status.textContent = fields.length ? text.loaded(fields.length) : text.empty;
    } catch (error) {
      status.textContent = friendlyError(String(error.message || error));
    }
  }

  language.addEventListener('change', () => {
    currentLocale = language.value === 'fi-FI' ? 'fi-FI' : 'en';
    localStorage.setItem('panmentis-locale', currentLocale);
    localize();
    loadSchema();
  });
  document.getElementById('refresh').addEventListener('click', loadSchema);
  localize();
  loadSchema();
})();
