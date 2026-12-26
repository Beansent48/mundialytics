CREATE TABLE "pick_league" (
	"id" text PRIMARY KEY NOT NULL,
	"name" text NOT NULL,
	"code" text NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "pick_league_code_unique" UNIQUE("code")
);
--> statement-breakpoint
CREATE TABLE "pick_league_member" (
	"league_id" text NOT NULL,
	"user_id" text NOT NULL,
	"alias" text NOT NULL,
	"joined_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "pick_league_member_league_id_user_id_pk" PRIMARY KEY("league_id","user_id")
);
--> statement-breakpoint
CREATE TABLE "pick_question" (
	"id" text PRIMARY KEY NOT NULL,
	"day" text NOT NULL,
	"fixture" text NOT NULL,
	"competition" text NOT NULL,
	"competition_name" text NOT NULL,
	"slug" text NOT NULL,
	"home" text NOT NULL,
	"away" text NOT NULL,
	"kickoff" timestamp with time zone NOT NULL,
	"market" text NOT NULL,
	"featured" boolean DEFAULT false NOT NULL,
	"model_answer" text NOT NULL,
	"model_points" integer,
	"actual" text,
	"status" text DEFAULT 'open' NOT NULL,
	"checked_at" timestamp with time zone,
	CONSTRAINT "pick_question_market" CHECK ("pick_question"."market" in ('result', 'goals', 'corners', 'cards')),
	CONSTRAINT "pick_question_status" CHECK ("pick_question"."status" in ('open', 'settled', 'void')),
	CONSTRAINT "pick_question_settled_has_actual" CHECK ("pick_question"."status" <> 'settled' or "pick_question"."actual" is not null)
);
--> statement-breakpoint
CREATE TABLE "user_pick" (
	"user_id" text NOT NULL,
	"question_id" text NOT NULL,
	"answer" text NOT NULL,
	"points" integer,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "user_pick_user_id_question_id_pk" PRIMARY KEY("user_id","question_id")
);
--> statement-breakpoint
ALTER TABLE "squadlab_run" DROP CONSTRAINT "squadlab_run_mode";--> statement-breakpoint
ALTER TABLE "squadlab_run" ADD COLUMN "challenge_day" text;--> statement-breakpoint
ALTER TABLE "squadlab_run" ADD COLUMN "challenge_score" integer;--> statement-breakpoint
ALTER TABLE "pick_league_member" ADD CONSTRAINT "pick_league_member_league_id_pick_league_id_fk" FOREIGN KEY ("league_id") REFERENCES "public"."pick_league"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "pick_league_member" ADD CONSTRAINT "pick_league_member_user_id_user_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."user"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "user_pick" ADD CONSTRAINT "user_pick_user_id_user_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."user"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "user_pick" ADD CONSTRAINT "user_pick_question_id_pick_question_id_fk" FOREIGN KEY ("question_id") REFERENCES "public"."pick_question"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE INDEX "pick_league_member_user_idx" ON "pick_league_member" USING btree ("user_id");--> statement-breakpoint
CREATE UNIQUE INDEX "pick_league_member_alias_idx" ON "pick_league_member" USING btree ("league_id",lower("alias"));--> statement-breakpoint
CREATE INDEX "pick_question_day_idx" ON "pick_question" USING btree ("day");--> statement-breakpoint
CREATE INDEX "pick_question_status_idx" ON "pick_question" USING btree ("status","kickoff");--> statement-breakpoint
CREATE INDEX "user_pick_question_idx" ON "user_pick" USING btree ("question_id");--> statement-breakpoint
CREATE UNIQUE INDEX "squadlab_run_challenge_idx" ON "squadlab_run" USING btree ("user_id","challenge_day");--> statement-breakpoint
ALTER TABLE "squadlab_run" ADD CONSTRAINT "squadlab_run_challenge" CHECK (("squadlab_run"."mode" = 'daily') = ("squadlab_run"."challenge_day" is not null));--> statement-breakpoint
ALTER TABLE "squadlab_run" ADD CONSTRAINT "squadlab_run_mode" CHECK ("squadlab_run"."mode" in ('draft', 'sandbox', 'historic', 'league', 'daily'));