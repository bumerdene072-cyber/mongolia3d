-- Transactional, operator-confirmed reservations. No payment or live partner feed is assumed.
BEGIN;
ALTER TABLE public.travel_listings ADD COLUMN capacity_guests integer CHECK(capacity_guests BETWEEN 1 AND 500);
ALTER TABLE public.booking_requests ADD COLUMN request_key uuid;
ALTER TABLE public.booking_requests ADD COLUMN quoted_price_mnt bigint CHECK(quoted_price_mnt>=0);
ALTER TABLE public.booking_requests ADD COLUMN quoted_unit text CHECK(quoted_unit IN ('night','person','trip'));
ALTER TABLE public.booking_requests ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now();
CREATE UNIQUE INDEX booking_request_idempotency ON public.booking_requests(user_id,request_key);
CREATE INDEX booking_inventory_lookup ON public.booking_requests(listing_id,arrival,departure) WHERE status='accepted';
-- All writes use the security-definer functions below; do not expose direct status mutation.
REVOKE INSERT(listing_id,arrival,departure,guests,contact,notes), UPDATE(status) ON public.booking_requests FROM authenticated;
DROP POLICY booking_insert ON public.booking_requests;
DROP POLICY booking_admin_update ON public.booking_requests;
CREATE OR REPLACE FUNCTION public.booking_create(p_listing uuid,p_arrival date,p_departure date,p_guests integer,p_contact text,p_notes text,p_key uuid)
RETURNS public.booking_requests LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE l public.travel_listings; b public.booking_requests; uid uuid:=auth.uid(); local_today date:=(now() AT TIME ZONE 'Asia/Ulaanbaatar')::date;
BEGIN
 IF uid IS NULL THEN RAISE EXCEPTION 'authentication_required' USING ERRCODE='42501'; END IF;
 IF p_key IS NULL OR p_listing IS NULL OR p_arrival IS NULL OR p_departure IS NULL OR p_guests IS NULL OR p_arrival<local_today OR p_arrival>local_today+730 OR p_departure<p_arrival OR p_departure>p_arrival+30 OR p_guests NOT BETWEEN 1 AND 50 OR p_contact IS NULL OR length(trim(p_contact)) NOT BETWEEN 3 AND 200 OR length(coalesce(p_notes,''))>2000 THEN RAISE EXCEPTION 'invalid_request' USING ERRCODE='22023'; END IF;
 SELECT * INTO b FROM public.booking_requests WHERE user_id=uid AND request_key=p_key;
 IF FOUND THEN
  IF b.listing_id<>p_listing OR b.arrival<>p_arrival OR b.departure<>p_departure OR b.guests<>p_guests OR b.contact<>trim(p_contact) OR b.notes<>coalesce(p_notes,'') THEN RAISE EXCEPTION 'idempotency_conflict' USING ERRCODE='23505'; END IF;
  RETURN b;
 END IF;
 SELECT x.* INTO l FROM public.travel_listings x JOIN public.gis_records p ON p.id=x.place_id WHERE x.id=p_listing AND x.status='published' AND p.status='published';
 IF NOT FOUND THEN RAISE EXCEPTION 'listing_unavailable' USING ERRCODE='P0002'; END IF;
 IF l.capacity_guests IS NOT NULL AND p_guests>l.capacity_guests THEN RAISE EXCEPTION 'capacity_exceeded' USING ERRCODE='22023'; END IF;
 IF l.price_unit='night' AND p_departure<=p_arrival THEN RAISE EXCEPTION 'invalid_stay_dates' USING ERRCODE='22023'; END IF;
 INSERT INTO public.booking_requests(user_id,listing_id,arrival,departure,guests,contact,notes,request_key,quoted_price_mnt,quoted_unit)
 VALUES(uid,p_listing,p_arrival,p_departure,p_guests,trim(p_contact),coalesce(p_notes,''),p_key,l.price_mnt,l.price_unit)
 ON CONFLICT(user_id,request_key) DO NOTHING RETURNING * INTO b;
 IF NOT FOUND THEN
  SELECT * INTO STRICT b FROM public.booking_requests WHERE user_id=uid AND request_key=p_key;
  IF b.listing_id<>p_listing OR b.arrival<>p_arrival OR b.departure<>p_departure OR b.guests<>p_guests OR b.contact<>trim(p_contact) OR b.notes<>coalesce(p_notes,'') THEN RAISE EXCEPTION 'idempotency_conflict' USING ERRCODE='23505'; END IF;
 END IF;
 RETURN b;
END $$;
CREATE OR REPLACE FUNCTION public.booking_transition(p_id uuid,p_status text)
RETURNS public.booking_requests LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE b public.booking_requests; l public.travel_listings; uid uuid:=auth.uid(); admin boolean:=public.is_gis_admin(); day date; used integer; stopdate date;
BEGIN
 IF uid IS NULL THEN RAISE EXCEPTION 'authentication_required' USING ERRCODE='42501'; END IF;
 SELECT * INTO b FROM public.booking_requests WHERE id=p_id;
 IF NOT FOUND OR (NOT admin AND b.user_id<>uid) THEN RAISE EXCEPTION 'not_found' USING ERRCODE='P0002'; END IF;
 -- Lock listing before booking to serialize all accept/cancel operations for its inventory.
 SELECT * INTO STRICT l FROM public.travel_listings WHERE id=b.listing_id FOR UPDATE;
 SELECT * INTO STRICT b FROM public.booking_requests WHERE id=p_id FOR UPDATE;
 IF b.status=p_status THEN RETURN b; END IF;
 IF NOT ((admin AND b.status='requested' AND p_status IN ('accepted','declined','cancelled')) OR (b.status='requested' AND p_status='cancelled' AND b.user_id=uid) OR (admin AND b.status='accepted' AND p_status='cancelled')) THEN RAISE EXCEPTION 'invalid_transition' USING ERRCODE='22023'; END IF;
 IF p_status='accepted' THEN
  IF l.status<>'published' OR NOT EXISTS(SELECT 1 FROM public.gis_records p WHERE p.id=l.place_id AND p.status='published') OR b.arrival<(now() AT TIME ZONE 'Asia/Ulaanbaatar')::date THEN RAISE EXCEPTION 'listing_unavailable' USING ERRCODE='P0002'; END IF;
  IF l.capacity_guests IS NULL THEN RAISE EXCEPTION 'capacity_not_configured' USING ERRCODE='22023'; END IF;
  stopdate:=CASE WHEN b.quoted_unit='night' THEN b.departure ELSE b.departure+1 END;
  IF stopdate<=b.arrival THEN RAISE EXCEPTION 'invalid_stay_dates' USING ERRCODE='22023'; END IF;
  FOR day IN SELECT g::date FROM generate_series(b.arrival::timestamp,(stopdate-1)::timestamp,interval '1 day') g LOOP
   SELECT coalesce(sum(x.guests),0) INTO used FROM public.booking_requests x WHERE x.listing_id=l.id AND x.status='accepted' AND x.id<>b.id AND x.arrival<=day AND (CASE WHEN x.quoted_unit='night' THEN x.departure ELSE x.departure+1 END)>day;
   IF used+b.guests>l.capacity_guests THEN RAISE EXCEPTION 'capacity_exceeded' USING ERRCODE='22023'; END IF;
  END LOOP;
 END IF;
 UPDATE public.booking_requests SET status=p_status,updated_at=now() WHERE id=b.id RETURNING * INTO b;RETURN b;
END $$;
REVOKE ALL ON FUNCTION public.booking_create(uuid,date,date,integer,text,text,uuid),public.booking_transition(uuid,text) FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION public.booking_create(uuid,date,date,integer,text,text,uuid),public.booking_transition(uuid,text) TO authenticated;
COMMIT;
