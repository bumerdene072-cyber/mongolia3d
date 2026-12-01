-- Disposable test database only. Never run these fixture inserts in production.
\set ON_ERROR_STOP on
INSERT INTO auth.users(id) VALUES('11111111-1111-4111-8111-111111111111'),('22222222-2222-4222-8222-222222222222'),('33333333-3333-4333-8333-333333333333');
INSERT INTO public.gis_records(id,category,lon,lat,names,source,license,status) VALUES('ci-fixture','stay',106,47,'{"en":"CI only"}','https://example.invalid','test','published');
INSERT INTO public.travel_listings(id,place_id,kind,title,price_mnt,price_unit,status,capacity_guests) VALUES('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','ci-fixture','camp','CI only',100000,'night','published',3);
SET ROLE authenticated;
SELECT set_config('request.jwt.claims','{"sub":"11111111-1111-4111-8111-111111111111","app_metadata":{}}',false);
DO $$
DECLARE a public.booking_requests; b public.booking_requests;
BEGIN
 a:=public.booking_create('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',current_date+2,current_date+4,2,'test-contact','','aaaaaaaa-1111-4111-8111-111111111111');
 b:=public.booking_create('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',current_date+2,current_date+4,2,'test-contact','','aaaaaaaa-1111-4111-8111-111111111111');
 IF a.id<>b.id OR a.quoted_price_mnt<>100000 OR a.status<>'requested' THEN RAISE EXCEPTION 'idempotency/quote failed'; END IF;
 BEGIN
  PERFORM public.booking_create('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',current_date+2,current_date+4,1,'test-contact','','aaaaaaaa-1111-4111-8111-111111111111');
  RAISE EXCEPTION 'conflicting idempotency allowed';
 EXCEPTION WHEN unique_violation THEN NULL; END;
 BEGIN
  UPDATE public.booking_requests SET status='accepted' WHERE id=a.id;
  RAISE EXCEPTION 'direct update allowed';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 BEGIN
  PERFORM public.booking_transition(a.id,'accepted');RAISE EXCEPTION 'non-admin accepted';
 EXCEPTION WHEN invalid_parameter_value THEN NULL; END;
END $$;
SELECT set_config('request.jwt.claims','{"sub":"22222222-2222-4222-8222-222222222222","app_metadata":{}}',false);
DO $$
BEGIN
 IF EXISTS(SELECT 1 FROM public.booking_requests WHERE request_key='aaaaaaaa-1111-4111-8111-111111111111') THEN RAISE EXCEPTION 'private booking leaked'; END IF;
 PERFORM public.booking_create('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',current_date+3,current_date+5,2,'test-contact-2','','aaaaaaaa-2222-4222-8222-222222222222');
END $$;
SELECT set_config('request.jwt.claims','{"sub":"33333333-3333-4333-8333-333333333333","app_metadata":{"role":"gis_admin"}}',false);
DO $$
DECLARE a uuid; b uuid; r public.booking_requests;
BEGIN
 SELECT id INTO a FROM public.booking_requests WHERE request_key='aaaaaaaa-1111-4111-8111-111111111111';
 SELECT id INTO b FROM public.booking_requests WHERE request_key='aaaaaaaa-2222-4222-8222-222222222222';
 r:=public.booking_transition(a,'accepted');IF r.status<>'accepted' THEN RAISE EXCEPTION 'accept failed';END IF;
 BEGIN
  PERFORM public.booking_transition(b,'accepted');RAISE EXCEPTION 'overbooking allowed';
 EXCEPTION WHEN invalid_parameter_value THEN NULL;END;
 PERFORM public.booking_transition(a,'cancelled');
 r:=public.booking_transition(b,'accepted');IF r.status<>'accepted' THEN RAISE EXCEPTION 'capacity not released';END IF;
END $$;
RESET ROLE;
SELECT 'BOOKING_DATABASE_TESTS_PASS' AS result;
