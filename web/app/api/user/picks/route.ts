import { savePick } from "@/lib/picks-data";
import { BadRequest, readJson, withUser } from "@/lib/user-route";

export const dynamic = "force-dynamic";

/** Answer one question, or change the answer while the match has not started. */
export const PUT = withUser(async (userId, request) => {
  const { question, answer } = await readJson(request);
  if (typeof question !== "string" || question.length > 200) {
    throw new BadRequest("question is required");
  }
  return savePick(userId, question, answer);
});
