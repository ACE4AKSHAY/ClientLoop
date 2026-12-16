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

-- Historical fixtures are internal only. No invented GitHub IDs or issue links.
do $$
declare
 org uuid:='10000000-0000-4000-8000-000000000002';
 actor uuid:='10000000-0000-4000-8000-000000000003';
 source feedback%rowtype;
 developer uuid;
 tid uuid;
 rid uuid;
 feature text;
 title text;
 fix text;
 cause text;
 j integer;
begin
 foreach j in array array[1,6] loop
 select * into strict source from feedback where id=md5('feedback'||j)::uuid;
 if exists(select 1 from tickets where feedback_id=source.id) then continue; end if;
 developer:=md5(case when j=1 then 'developer1' else 'developer2' end)::uuid;
 tid:=md5('ticket'||j)::uuid;
 rid:=md5('resolution'||j)::uuid;
 feature:=case when j=1 then 'dashboard' else 'payments' end;
 title:=case when j=1 then 'Dashboard loads slowly' else 'Payment gateway timeout' end;
 cause:=case when j=1 then 'Full scan on order totals' else 'Checkout timeout too short' end;
 fix:=case when j=1 then 'Rahul fixed slow dashboard order totals by adding a compound index.' else 'Meera adjusted the payment gateway timeout and verified reconciliation.' end;
 insert into extracted_issues(id,organization_id,feedback_id,category,feature,summary,severity,urgency,confidence,structured_data)
 values(md5('issue'||j)::uuid,org,source.id,'bug',feature,title,'medium','medium',1,jsonb_build_object('feature',feature,'summary',title));
 insert into tickets(id,organization_id,feedback_id,issue_id,title,body,priority,status,created_at,dedup_key)
 values(tid,org,source.id,md5('issue'||j)::uuid,title,source.original_content,'medium','verified',source.submitted_at,encode(sha256(convert_to(source.id::text||':0','UTF8')),'hex'));
 insert into assignments(id,organization_id,ticket_id,developer_id,assignment_reason,recommendation_confidence,approved_by)
 values(md5('assignment'||j)::uuid,org,tid,developer,'Demo project owner',1,actor);
 insert into resolutions(id,organization_id,ticket_id,developer_id,root_cause,technical_explanation,resolution_description,changed_components,testing_evidence,verified,verified_by,verification_source,verified_at,resolved_at)
 values(rid,org,tid,developer,cause,cause,fix,array[feature],'Synthetic regression check',true,actor,'Demo QA fixture',source.submitted_at+interval '6 hours',source.submitted_at+interval '4 hours');
 insert into memories(id,organization_id,client_id,project_id,feedback_id,source_id,category,content,metadata,occurred_at,created_at)
 values(md5('fix'||j)::uuid,org,source.client_id,source.project_id,source.id,rid,'resolution','Verified fix. '||fix,
 jsonb_build_object('feature',feature,'developer_id',developer,'root_cause',cause),source.submitted_at+interval '6 hours',source.submitted_at+interval '6 hours');
 update feedback set processing_status='resolved' where id=source.id;
 end loop;
 insert into client_promises(id,organization_id,client_id,project_id,description,responsible_user_id,deadline,status,source_feedback_id)
 values(md5('promise3')::uuid,org,md5('client1')::uuid,md5('project1')::uuid,'Send the dashboard performance report',actor,'2026-12-12','pending',md5('feedback3')::uuid) on conflict do nothing;
 foreach j in array array[1,2,3,4,6] loop
 select * into strict source from feedback where id=md5('feedback'||j)::uuid;
 insert into memories(id,organization_id,client_id,project_id,feedback_id,source_id,category,content,metadata,occurred_at,created_at)
 values(md5('mem'||j)::uuid,org,source.client_id,source.project_id,source.id,case when j=3 then md5('promise3')::uuid else source.id end,
 case j when 2 then 'preference' when 3 then 'promise' else 'feedback' end,source.original_content,
 jsonb_build_object('feature',case when j=6 then 'payments' else 'dashboard' end),source.submitted_at,source.submitted_at) on conflict do nothing;
 end loop;
end $$;
