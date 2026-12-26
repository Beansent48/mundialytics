import { getTranslations } from "next-intl/server";

const BLOCKS = [
  ["dataStored", "dataStoredBody"],
  ["dataLogs", "dataLogsBody"],
  ["dataNotStored", "dataNotStoredBody"],
  ["dataRights", "dataRightsBody"],
] as const;

/**
 * What the site keeps about a person. Shown in Settings and on /privacy.
 *
 * Every sentence describes something in the code: the tables in `lib/db/`, the
 * session hook in `lib/auth.ts`, Caddy's access log and the 14-day dumps of
 * `docker/backup-postgres.sh`. Change one of those and this text changes too.
 *
 * The contact is PRIVACY_CONTACT_EMAIL, read per request; with none set the
 * line is left out rather than pointing at an address that is not there.
 */
export async function DataPrivacy() {
  const t = await getTranslations("settings");
  const contact = process.env.PRIVACY_CONTACT_EMAIL;

  return (
    <>
      <p className="mt-3 text-[0.87rem] leading-relaxed text-muted">{t("dataLead")}</p>
      <div className="mt-7 space-y-6">
        {BLOCKS.map(([title, body]) => (
          <div key={title}>
            <h3 className="text-[0.82rem] font-semibold">{t(title)}</h3>
            <p className="mt-1 text-[0.84rem] leading-relaxed text-muted">{t(body)}</p>
          </div>
        ))}
        {contact ? (
          <p className="text-[0.82rem] text-dim">
            {t("dataContact")}{" "}
            <a href={`mailto:${contact}`} className="text-brand hover:underline">
              {contact}
            </a>
          </p>
        ) : null}
      </div>
    </>
  );
}
