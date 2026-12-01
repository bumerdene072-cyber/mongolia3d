-- Apply after 001_postgis.sql in Supabase SQL editor.
CREATE OR REPLACE FUNCTION public.is_gis_admin() RETURNS boolean LANGUAGE sql STABLE SET search_path='' AS $$ SELECT coalesce(auth.jwt()->'app_metadata'->>'role' = 'gis_admin',false) $$;
CREATE TABLE public.gis_records (
 id text PRIMARY KEY CHECK(length(id) BETWEEN 1 AND 100),
 category text NOT NULL CHECK(category IN ('nature','heritage','city','region','stay','service')),
 lon double precision NOT NULL CHECK(lon BETWEEN 85 AND 121),
 lat double precision NOT NULL CHECK(lat BETWEEN 40 AND 53),
 names jsonb NOT NULL CHECK(jsonb_typeof(names)='object'),
 descriptions jsonb NOT NULL DEFAULT '{}' CHECK(jsonb_typeof(descriptions)='object'),
 source text NOT NULL CHECK(length(source)<=1000),
 license text NOT NULL CHECK(length(license) BETWEEN 1 AND 200),
 status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','published','hidden')),
 media jsonb NOT NULL DEFAULT '[]' CHECK(jsonb_typeof(media)='array'),
 updated_at timestamptz NOT NULL DEFAULT now(),
 location geography(Point,4326) GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lon,lat),4326)::geography) STORED
);
CREATE INDEX gis_records_geo ON public.gis_records USING gist(location);
CREATE TABLE public.travel_listings (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 place_id text NOT NULL REFERENCES public.gis_records(id),
 kind text NOT NULL CHECK(kind IN ('hotel','camp','tour','guide','transport')),
 title text NOT NULL CHECK(length(title) BETWEEN 1 AND 200),
 description text NOT NULL DEFAULT '' CHECK(length(description)<=4000),
 price_mnt bigint CHECK(price_mnt>=0 AND price_mnt<=1000000000),
 price_unit text NOT NULL DEFAULT 'night' CHECK(price_unit IN ('night','person','trip')),
 status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','published','hidden')),
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.booking_requests (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 user_id uuid NOT NULL DEFAULT auth.uid() REFERENCES auth.users ON DELETE CASCADE,
 listing_id uuid NOT NULL REFERENCES public.travel_listings(id),
 arrival date NOT NULL, departure date NOT NULL CHECK(departure>=arrival),
 guests int NOT NULL CHECK(guests BETWEEN 1 AND 50),
 contact text NOT NULL CHECK(length(contact) BETWEEN 3 AND 200),
 notes text NOT NULL DEFAULT '' CHECK(length(notes)<=2000),
 status text NOT NULL DEFAULT 'requested' CHECK(status IN ('requested','accepted','declined','cancelled')),
 created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.gis_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.travel_listings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.booking_requests ENABLE ROW LEVEL SECURITY;
CREATE POLICY gis_read ON public.gis_records FOR SELECT USING(status='published' OR public.is_gis_admin());
CREATE POLICY gis_admin ON public.gis_records FOR ALL TO authenticated USING(public.is_gis_admin()) WITH CHECK(public.is_gis_admin());
CREATE POLICY listings_read ON public.travel_listings FOR SELECT USING(status='published' OR public.is_gis_admin());
CREATE POLICY listings_admin ON public.travel_listings FOR ALL TO authenticated USING(public.is_gis_admin()) WITH CHECK(public.is_gis_admin());
CREATE POLICY booking_own_read ON public.booking_requests FOR SELECT TO authenticated USING(auth.uid()=user_id OR public.is_gis_admin());
CREATE POLICY booking_insert ON public.booking_requests FOR INSERT TO authenticated WITH CHECK(auth.uid()=user_id AND status='requested' AND arrival>=current_date AND EXISTS(SELECT 1 FROM public.travel_listings l WHERE l.id=listing_id AND l.status='published'));
CREATE POLICY booking_admin_update ON public.booking_requests FOR UPDATE TO authenticated USING(public.is_gis_admin()) WITH CHECK(public.is_gis_admin());
REVOKE ALL ON public.booking_requests FROM anon,authenticated;
GRANT SELECT ON public.booking_requests TO authenticated;
GRANT INSERT(listing_id,arrival,departure,guests,contact,notes) ON public.booking_requests TO authenticated;
GRANT UPDATE(status) ON public.booking_requests TO authenticated;
GRANT SELECT ON public.gis_records,public.travel_listings TO anon,authenticated;
GRANT INSERT,UPDATE,DELETE ON public.gis_records,public.travel_listings TO authenticated;

-- A public list of intentionally suppressed source IDs, no drafts or user data.
CREATE OR REPLACE FUNCTION public.gis_hidden_ids() RETURNS SETOF text LANGUAGE sql STABLE SECURITY DEFINER SET search_path='' AS $$ SELECT id FROM public.gis_records WHERE status='hidden' $$;
REVOKE ALL ON FUNCTION public.gis_hidden_ids() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.gis_hidden_ids() TO anon,authenticated;
DROP POLICY listings_read ON public.travel_listings;
CREATE POLICY listings_read ON public.travel_listings FOR SELECT USING(public.is_gis_admin() OR (status='published' AND EXISTS(SELECT 1 FROM public.gis_records p WHERE p.id=place_id AND p.status='published')));
