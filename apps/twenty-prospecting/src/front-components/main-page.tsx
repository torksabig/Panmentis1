import { useState } from 'react';
import { RestApiClient } from 'twenty-client-sdk/rest';
import { defineFrontComponent } from 'twenty-sdk/define';
import { Button, Field, Textarea } from 'twenty-ui/primitives/input';
import { Section } from 'twenty-ui/components/layout';
import { Heading } from 'twenty-ui/primitives/typography';
import { themeCssVariables } from 'twenty-ui/theme';

import { MAIN_PAGE_FRONT_COMPONENT_UNIVERSAL_IDENTIFIER } from 'src/constants/universal-identifiers';

type Language = 'fi' | 'en';

type ProspectingResponse = {
  ok?: boolean;
  result?: unknown;
  error?: string;
};

const COPY = {
  fi: {
    title: 'Prospektointi',
    description: 'Etsi yrityksiä ja päätöksentekijöitä verkosta. Varmennetut tiedot tallentuvat Twentyyn lähteineen.',
    request: 'Mitä etsit?',
    placeholder: 'Esim. 10 suomalaista betonialan yritystä, toimitusjohtajan nimi ja julkinen suora puhelinnumero.',
    note: 'Kirjoita toimiala, alue, haettavat roolit ja määrä (enintään 10 yritystä). Agentti tarkistaa ensin Twentyn duplikaatit.',
    search: 'Hae ja päivitä Twenty',
    searching: 'Haetaan ja tarkistetaan lähteitä…',
    result: 'Agentin tulos',
    error: 'Haku epäonnistui. Yritä uudelleen.',
    webSearch: 'Sisäinen MCP tekee verkkotutkimuksen ja palauttaa lähteet. Twenty tarkistaa duplikaatit ja päivittää CRM:n.',
    required: 'Kirjoita vähintään 8 merkkiä.',
  },
  en: {
    title: 'Prospecting',
    description: 'Find companies and decision-makers online. Verified details are saved to Twenty with their sources.',
    request: 'What are you looking for?',
    placeholder: 'For example: 10 Finnish concrete companies, CEO names, and publicly listed direct phone numbers.',
    note: 'Include industry, region, roles, and quantity (up to 10 companies). The agent checks Twenty for duplicates first.',
    search: 'Search and update Twenty',
    searching: 'Searching and checking sources…',
    result: 'Agent result',
    error: 'The search failed. Try again.',
    webSearch: 'The internal MCP performs web research and returns sources. Twenty checks for duplicates and updates the CRM.',
    required: 'Enter at least 8 characters.',
  },
} satisfies Record<Language, Record<string, string>>;

const MainPage = () => {
  const [language, setLanguage] = useState<Language>('fi');
  const [request, setRequest] = useState('');
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const [isSearching, setIsSearching] = useState(false);
  const copy = COPY[language];

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = request.trim();
    if (trimmed.length < 8 || isSearching) {
      setError(copy.required);
      return;
    }

    setIsSearching(true);
    setError('');
    setResult('');

    try {
      const response = await new RestApiClient().post<ProspectingResponse>(
        '/s/prospecting/run',
        { request: trimmed },
      );
      if (!response?.ok) {
        throw new Error(response?.error || copy.error);
      }
      setResult(
        typeof response.result === 'string'
          ? response.result
          : JSON.stringify(response.result, null, 2),
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : copy.error);
    } finally {
      setIsSearching(false);
    }
  };

  return (
    <main
      style={{
        boxSizing: 'border-box',
        display: 'flex',
        flexDirection: 'column',
        gap: themeCssVariables.spacing[6],
        margin: '0 auto',
        maxWidth: '900px',
        padding: themeCssVariables.spacing[8],
        width: '100%',
      }}
    >
      <Section.Root>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: themeCssVariables.spacing[3] }}>
          <div>
            <Heading level={1}>{copy.title}</Heading>
            <p style={{ color: themeCssVariables.font.color.secondary, lineHeight: 1.5 }}>
              {copy.description}
            </p>
          </div>
          <div aria-label="Language" style={{ display: 'flex', gap: themeCssVariables.spacing[1], flexShrink: 0 }}>
            <Button type="button" size="sm" variant={language === 'fi' ? 'solid' : 'outline'} color="accent" onClick={() => setLanguage('fi')} aria-pressed={language === 'fi'}>FI</Button>
            <Button type="button" size="sm" variant={language === 'en' ? 'solid' : 'outline'} color="accent" onClick={() => setLanguage('en')} aria-pressed={language === 'en'}>EN</Button>
          </div>
        </div>
      </Section.Root>

      <form onSubmit={handleSubmit}>
        <Field.Root invalid={Boolean(error)}>
          <Field.Label>{copy.request}</Field.Label>
          <Textarea
            autoResize
            maxRows={8}
            minLength={8}
            maxLength={2000}
            placeholder={copy.placeholder}
            value={request}
            disabled={isSearching}
            onValueChange={setRequest}
            style={{ width: '100%' }}
          />
          <Field.Description>{copy.note}</Field.Description>
          {error && <Field.Error match>{error}</Field.Error>}
        </Field.Root>
        <div style={{ marginTop: themeCssVariables.spacing[3] }}>
          <Button type="submit" variant="solid" color="accent" loading={isSearching} disabled={isSearching}>
            {isSearching ? copy.searching : copy.search}
          </Button>
        </div>
      </form>

      <p style={{ color: themeCssVariables.font.color.tertiary, fontSize: themeCssVariables.font.size.sm, lineHeight: 1.5 }}>
        {copy.webSearch}
      </p>

      {result && (
        <Section.Root>
          <Section.Header title={copy.result} />
          <pre
            style={{
              background: themeCssVariables.background.secondary,
              borderRadius: themeCssVariables.border.radius.md,
              color: themeCssVariables.font.color.primary,
              fontFamily: themeCssVariables.font.family,
              fontSize: themeCssVariables.font.size.sm,
              lineHeight: 1.6,
              maxWidth: '100%',
              overflow: 'auto',
              padding: themeCssVariables.spacing[4],
              whiteSpace: 'pre-wrap',
              overflowWrap: 'anywhere',
            }}
          >
            {result}
          </pre>
        </Section.Root>
      )}
    </main>
  );
};

export default defineFrontComponent({
  universalIdentifier: MAIN_PAGE_FRONT_COMPONENT_UNIVERSAL_IDENTIFIER,
  name: 'prospecting-page',
  description: 'Research prospects and update their company and person records in Twenty.',
  component: MainPage,
});
