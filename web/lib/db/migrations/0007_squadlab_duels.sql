CREATE TABLE "squadlab_duel" (
	"id" text PRIMARY KEY NOT NULL,
	"code" text NOT NULL,
	"status" text NOT NULL,
	"host_id" text NOT NULL,
	"guest_id" text,
	"host_alias" text NOT NULL,
	"guest_alias" text,
	"host_seed" bigint NOT NULL,
	"guest_seed" bigint NOT NULL,
	"match_seed" bigint NOT NULL,
	"host_draft" jsonb NOT NULL,
	"guest_draft" jsonb NOT NULL,
	"deadline" timestamp with time zone,
	"result" jsonb,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"finished_at" timestamp with time zone,
	CONSTRAINT "squadlab_duel_code_unique" UNIQUE("code"),
	CONSTRAINT "squadlab_duel_status" CHECK ("squadlab_duel"."status" in ('waiting', 'drafting', 'finished')),
	CONSTRAINT "squadlab_duel_two_people" CHECK ("squadlab_duel"."guest_id" <> "squadlab_duel"."host_id"),
	CONSTRAINT "squadlab_duel_started" CHECK (("squadlab_duel"."status" = 'waiting') = ("squadlab_duel"."guest_id" is null)),
	CONSTRAINT "squadlab_duel_finished" CHECK (("squadlab_duel"."status" = 'finished') = ("squadlab_duel"."result" is not null))
);
--> statement-breakpoint
ALTER TABLE "squadlab_run" ADD COLUMN "modifiers" text[] DEFAULT '{}' NOT NULL;--> statement-breakpoint
ALTER TABLE "user_settings" ADD COLUMN "nickname" text;--> statement-breakpoint
ALTER TABLE "squadlab_duel" ADD CONSTRAINT "squadlab_duel_host_id_user_id_fk" FOREIGN KEY ("host_id") REFERENCES "public"."user"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "squadlab_duel" ADD CONSTRAINT "squadlab_duel_guest_id_user_id_fk" FOREIGN KEY ("guest_id") REFERENCES "public"."user"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE INDEX "squadlab_duel_host_idx" ON "squadlab_duel" USING btree ("host_id","created_at");--> statement-breakpoint
CREATE INDEX "squadlab_duel_guest_idx" ON "squadlab_duel" USING btree ("guest_id","created_at");--> statement-breakpoint
CREATE UNIQUE INDEX "user_settings_nickname_idx" ON "user_settings" USING btree (lower("nickname"));