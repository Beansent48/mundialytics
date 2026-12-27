import { createTransport, type Transporter } from "nodemailer";

/**
 * Where an account email goes.
 *
 * Any SMTP account will do (`SMTP_URL`), so the choice of provider is a line in
 * `.env` and not code. With none set, the link is written to the server log
 * instead: a real, usable flow for one operator on their own machine, and the
 * reason `canSendMail` exists, so that a deployed site never tells somebody to
 * look for a message that nobody sent.
 */
export type AccountEmail = {
  to: string;
  subject: string;
  /** What the link does, in both languages: an account has no fixed one. */
  text: string;
  /** The one thing every account email is: a link to click. */
  url: string;
};

let transport: Transporter | undefined;

export async function send({ to, subject, text, url }: AccountEmail): Promise<void> {
  const smtp = process.env.SMTP_URL;
  if (!smtp) {
    // One line, so it is findable in a dev server's output; `console.info`
    // rather than `log` because this is an operational event, not a debug print.
    console.info(`[mail] to=${to} subject="${subject}" url=${url}`);
    return;
  }
  transport ??= createTransport(smtp);
  try {
    await transport.sendMail({
      from: process.env.MAIL_FROM,
      to,
      subject: `Mundialytics · ${subject}`,
      text: `${text}\n\n${url}\n`,
    });
    // Never the link here: with it, whoever reads the log owns the account.
    console.info(`[mail] sent to=${to} subject="${subject}"`);
  } catch (error) {
    // Not rethrown: the reset form must answer the same whether or not the
    // address has an account, and only an account gets this far.
    console.error(`[mail] FAILED to=${to} subject="${subject}"`, error);
  }
}
