CREATE TABLE "xp_event" (
	"id" bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY (sequence name "xp_event_id_seq" INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START WITH 1 CACHE 1),
	"user_id" text NOT NULL,
	"source" text NOT NULL,
	"amount" integer NOT NULL,
	"code" text,
	"seen" boolean DEFAULT false NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "xp_event_source" CHECK ("xp_event"."source" in ('run', 'modifiers', 'daily', 'pick', 'duel', 'achievement')),
	CONSTRAINT "xp_event_amount" CHECK ("xp_event"."amount" > 0),
	CONSTRAINT "xp_event_code" CHECK (("xp_event"."source" = 'achievement') = ("xp_event"."code" is not null))
);
--> statement-breakpoint
ALTER TABLE "xp_event" ADD CONSTRAINT "xp_event_user_id_user_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."user"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE INDEX "xp_event_user_idx" ON "xp_event" USING btree ("user_id","id");--> statement-breakpoint
CREATE INDEX "xp_event_unseen_idx" ON "xp_event" USING btree ("user_id") WHERE not "xp_event"."seen";--> statement-breakpoint
CREATE INDEX "xp_event_created_idx" ON "xp_event" USING btree ("created_at");