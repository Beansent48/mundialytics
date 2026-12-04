ALTER TABLE "squadlab_run" DROP CONSTRAINT "squadlab_run_mode";--> statement-breakpoint
ALTER TABLE "squadlab_run" ADD COLUMN "competition" text;--> statement-breakpoint
ALTER TABLE "squadlab_run" ADD CONSTRAINT "squadlab_run_mode" CHECK ("squadlab_run"."mode" in ('draft', 'sandbox', 'historic', 'league'));