-- Synthetic examples only. Explicit opt-in for local development.
set local timezone='UTC';
set local search_path=clientloop,pg_catalog;
insert into organizations(id,name,created_at) values ('10000000-0000-4000-8000-000000000002','Loop Studio','2026-12-01T06:00:00Z') on conflict do nothing;
insert into users(id,organization_id,auth_user_id,name,email,role)
values ('10000000-0000-4000-8000-000000000003','10000000-0000-4000-8000-000000000002','10000000-0000-4000-8000-000000000001','Demo admin','demo@example.test','admin') on conflict do nothing;
do $$
declare
 org uuid:='10000000-0000-4000-8000-000000000002';
 actor uuid:='10000000-0000-4000-8000-000000000003';
 c uuid;
 p uuid;
 d uuid;
 f uuid;
 i integer;
 j integer;
begin
 for i in 1..3 loop
 c:=md5('client'||i)::uuid;
 p:=md5('project'||i)::uuid;
 d:=md5('developer'||i)::uuid;
 insert into clients(id,organization_id,name,industry,preferences,created_at)
 values(c,org,(array['Cedar & Co','FinchPay','Orbit Labs'])[i],(array['E-commerce','Fintech','SaaS'])[i],
 (array['Send written incident updates.','Include reconciliation evidence.','Provide mobile screenshots.'])[i],'2026-12-01T06:00:00Z') on conflict do nothing;
 insert into memory_settings(organization_id,client_id) values(org,c) on conflict do nothing;
 insert into projects(id,client_id,organization_id,name)
 values(p,c,org,(array['Merchant dashboard','Checkout','Workspace'])[i]) on conflict do nothing;
 insert into developers(id,organization_id,name,skills,workload)
 values(d,org,(array['Rahul','Meera','Anika'])[i],case i when 1 then array['PostgreSQL','dashboard','performance'] when 2 then array['payments','gateway','API'] else array['mobile','CSS','React'] end,i) on conflict do nothing;
 insert into developer_projects(organization_id,project_id,developer_id,repo_owner)
 values(org,p,d,true) on conflict do nothing;
 end loop;
 insert into developers(id,organization_id,name,skills,workload) values(md5('developer4')::uuid,org,'Kabir',array['dashboard','performance','React'],0) on conflict do nothing;
 insert into developer_projects values(org,md5('project1')::uuid,md5('developer4')::uuid,false) on conflict do nothing;
 for j in 1..7 loop
 i:=case when j<=5 then 1 else j-4 end;
 c:=md5('client'||i)::uuid;
 p:=md5('project'||i)::uuid;
 f:=md5('feedback'||j)::uuid;
 insert into feedback(id,organization_id,client_id,project_id,source,submitted_by,original_content,submitted_at)
 values(f,org,c,p,'synthetic',actor,
 (array['The merchant dashboard loads slowly. Order totals take 12 seconds to appear. This is a synthetic ClientLoop demo report.',
 'Please send written incident updates for our merchant dashboard.',
 'For our dashboard we will send a performance report by 2026-12-12.',
 'The dashboard loads slowly during the sale. Our team waits 15 seconds for order totals.',
 'Dashboard loads slowly again. It takes 12 seconds to display order totals.',
 'Payment gateway timeout after checkout. The payment status remains pending.',
 'Mobile layout shifts when the sidebar opens.'])[j],
 (array['2026-12-02','2026-12-03','2026-12-04','2026-12-10','2026-12-16','2026-12-15','2026-12-14'])[j]::date+time '10:00')
 on conflict do nothing;
 end loop;
end $$;
