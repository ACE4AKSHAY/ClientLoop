-- Optional, isolated synthetic workspace. Run once as the database operator.
-- No Auth account, sign-in method, or GitHub destination is created.
do $$
declare
  org uuid := gen_random_uuid();
  author uuid := gen_random_uuid();
  client uuid := gen_random_uuid();
  project uuid := gen_random_uuid();
  dev uuid := gen_random_uuid();
  report uuid;
  source uuid;
  issue uuid;
  ticket uuid;
  observed timestamptz;
  kind text;
  fix text;
  messages text[] := array[
    'The merchant dashboard loads slowly. Order totals take twelve seconds to appear.',
    'Please send written incident updates for our merchant dashboard.',
    'We will send the merchant a dashboard performance report.',
    'The dashboard loads slowly during a sale. We wait fifteen seconds for order totals.',
    'Our dashboard is slow when we filter paid orders by date. Totals take ten seconds.',
    'The merchant dashboard is slow again. Displaying order totals for paid orders for the last 30 days takes 12 seconds. The totals load correctly after the delay.'
  ];
begin
  perform set_config('search_path', 'clientloop,pg_catalog', true);
  perform pg_advisory_xact_lock(hashtext('clientloop-cedar-judge-v1'));
  if exists (select 1 from organizations where settings->>'fixture'='cedar-judge-v1') then
    return;
  end if;
  insert into organizations(id,name,settings)
    values (org,'Cedar Studio · Synthetic demo','{"fixture":"cedar-judge-v1"}');
  -- Internal attribution for fictional reports and verified fixes. No matching Auth identity.
  insert into users(id,organization_id,auth_user_id,name,email,role)
    values (author,org,gen_random_uuid(),'Demo author','fixture@example.test','admin');
  insert into clients(id,organization_id,name,industry,preferences)
    values (client,org,'Cedar & Co','E-commerce','Send written incident updates.');
  insert into memory_settings(organization_id,client_id) values (org,client);
  insert into projects(id,client_id,organization_id,name)
    values (project,client,org,'Merchant dashboard');
  insert into developers(id,organization_id,name,skills,workload) values
    (dev,org,'Rahul',array['PostgreSQL','dashboard','performance'],1),
    (gen_random_uuid(),org,'Kabir',array['dashboard','React'],0);
  insert into developer_projects(organization_id,project_id,developer_id,repo_owner)
    select org,project,id,id=dev from developers where organization_id=org;

  for i in 1..6 loop
    report := gen_random_uuid();
    observed := now() - (7-i)*interval '1 day';
    insert into feedback(id,organization_id,client_id,project_id,source,submitted_by,
                         original_content,submitted_at,processing_status)
      values (report,org,client,project,'synthetic',author,messages[i],observed,
              case when i in (1,5) then 'resolved' else 'new' end);
    -- Leave the newest report for the first real comparison.
    exit when i=6;
    source := report;
    kind := case i when 2 then 'preference' when 3 then 'promise' else 'feedback' end;
    if kind='promise' then
      source := gen_random_uuid();
      insert into client_promises(id,organization_id,client_id,project_id,description,
                                  responsible_user_id,source_feedback_id,entered_at)
        values (source,org,client,project,messages[i],author,report,observed);
    end if;
    insert into memories(organization_id,client_id,project_id,feedback_id,source_id,
                         category,content,metadata,occurred_at)
      values (org,client,project,report,source,kind,messages[i],'{"feature":"dashboard"}',observed);
    continue when i not in (1,5);
    issue := gen_random_uuid();
    ticket := gen_random_uuid();
    source := gen_random_uuid();
    fix := case when i=1 then 'Added a compound index for merchant order totals.'
                else 'Added a partial index for paid orders and checked the date filter.' end;
    insert into extracted_issues(id,organization_id,feedback_id,category,feature,summary,
                                 severity,urgency,confidence,structured_data)
      values (issue,org,report,'bug','dashboard',messages[i],'medium','medium',1,
              jsonb_build_object('feature','dashboard','summary',messages[i]));
    insert into tickets(id,organization_id,feedback_id,issue_id,title,body,priority,status,
                        created_at,dedup_key)
      values (ticket,org,report,issue,'Slow dashboard order totals',messages[i],'medium',
              'verified',observed,encode(sha256(convert_to(report::text||':0','UTF8')),'hex'));
    insert into assignments(organization_id,ticket_id,developer_id,assignment_reason,
                            recommendation_confidence,approved_by)
      values (org,ticket,dev,'Synthetic dashboard owner',1,author);
    insert into resolutions(id,organization_id,ticket_id,developer_id,root_cause,
                            technical_explanation,resolution_description,changed_components,
                            testing_evidence,verified,verified_by,verification_source,verified_at,resolved_at)
      values (source,org,ticket,dev,'Slow order aggregation',fix,fix,array['dashboard'],
              'Synthetic order totals check',true,author,'Synthetic QA fixture',
              observed+interval '2 hours',observed+interval '1 hour');
    insert into memories(organization_id,client_id,project_id,feedback_id,source_id,
                         category,content,metadata,occurred_at)
      values (org,client,project,report,source,'resolution',
              'Verified fix by Rahul for slow dashboard order totals. '||fix,
              jsonb_build_object('feature','dashboard','developer_id',dev),
              observed+interval '2 hours');
  end loop;
end $$;
