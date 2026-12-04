#!/usr/bin/env bash
# Called only by the manual environment-protected release job.
set -euo pipefail
[[ "$RELEASE_SHA" =~ ^[0-9a-f]{40}$ ]]
[[ "$TF_VAR_environment" == production || "$TF_VAR_environment" == preproduction ]]
export TF_VAR_release_sha="$RELEASE_SHA" TF_VAR_region="$AWS_REGION"

if [[ "$OPERATION" == retire ]]; then
  service="ledger-$TF_VAR_environment"
  target="ledger_$RELEASE_SHA"
  marker="/token-ledger/$TF_VAR_environment/releases/$RELEASE_SHA"
  info=$(aws ecs describe-services --cluster "$service" --services "$service")
  primary=$(jq -er '[.services[0].deployments[] | select(.status == "PRIMARY") | .taskDefinition] | if length == 1 then .[0] else error("expected one PRIMARY deployment") end' <<< "$info")
  network=$(jq -ce '.services[0].networkConfiguration | select(.awsvpcConfiguration.subnets | length > 0)' <<< "$info")
  serving=()
  while IFS= read -r definition; do
    taskdef=$(aws ecs describe-task-definition --task-definition "$definition")
    schema=$(jq -er '[.taskDefinition.containerDefinitions[] | select(.name == "web") | .environment[] | select(.name == "RELEASE_SCHEMA") | .value] | if length == 1 and (.[0] | test("^ledger_[a-z0-9_]{1,48}$")) then .[0] else error("missing web schema") end' <<< "$taskdef")
    serving+=("$schema")
  done < <(jq -r '.services[0].deployments[] | select(.status == "PRIMARY" or .status == "ACTIVE") | .taskDefinition' <<< "$info")
  ((${#serving[@]} > 0))
  parameters=$(aws ssm get-parameters-by-path --path "/token-ledger/$TF_VAR_environment/releases/" --recursive)
  last=$(jq -r 'if (.Parameters | length) > 0 then (.Parameters | max_by(.LastModifiedDate).Name | split("/") | last | "ledger_" + .) else empty end' <<< "$parameters")
  keep=$(printf '%s\n' "${serving[@]}" ${last:+"$last"} | sort -u | paste -sd, -)
  if [[ ",$keep," == *",$target,"* ]]; then
    echo "Cannot retire $target: it is serving or the last healthy release" >&2
    exit 1
  fi
  overrides=$(jq -nc --arg target "$target" --arg keep "$keep" '{containerOverrides:[{name:"migrate",command:["python","retire.py",$target],environment:[{name:"KEEP_SCHEMAS",value:$keep}]},{name:"web",command:["true"]}]}')
  started=$(aws ecs run-task --cluster "$service" --task-definition "$primary" --launch-type FARGATE --platform-version 1.4.0 --network-configuration "$network" --overrides "$overrides")
  task=$(jq -er 'if (.failures | length) == 0 and (.tasks | length) == 1 then .tasks[0].taskArn else error("retire task failed to start") end' <<< "$started")
  aws ecs wait tasks-stopped --cluster "$service" --tasks "$task"
  stopped=$(aws ecs describe-tasks --cluster "$service" --tasks "$task")
  if ! jq -e '[.tasks[0].containers[] | select(.name == "migrate") | .exitCode] == [0]' <<< "$stopped" >/dev/null; then
    echo "Retire task failed; inspect /ecs/$service" >&2
    exit 1
  fi
  err=$(mktemp "$RUNNER_TEMP/retire-error.XXXXXX")
  trap 'rm -f "$err"' EXIT
  if ! aws ssm delete-parameter --name "$marker" 2>"$err"; then
    grep -q 'ParameterNotFound' "$err" || { cat "$err" >&2; exit 1; }
  fi
  other=production
  [[ "$TF_VAR_environment" == production ]] && other=preproduction
  deleted=false
  if aws ssm get-parameter --name "/token-ledger/$other/releases/$RELEASE_SHA" > /dev/null 2>"$err"; then
    echo "Keeping image: $other still has a release marker"
  elif grep -q 'ParameterNotFound' "$err"; then
    result=$(aws ecr batch-delete-image --repository-name token-ledger --image-ids "imageTag=$RELEASE_SHA")
    jq -e '(.failures | length) == 0 and (.imageIds | length) == 1' <<< "$result" >/dev/null
    deleted=true
  else
    echo "Keeping image: could not check $other release marker" >&2
  fi
  if aws ssm get-parameter --name "$marker" >/dev/null 2>"$err"; then
    echo "Release marker still exists" >&2; exit 1
  else
    grep -q 'ParameterNotFound' "$err" || { cat "$err" >&2; exit 1; }
  fi
  if [[ "$deleted" == true ]]; then
    if aws ecr describe-images --repository-name token-ledger --image-ids "imageTag=$RELEASE_SHA" >/dev/null 2>"$err"; then
      echo "Image tag still exists" >&2; exit 1
    else
      grep -q 'ImageNotFoundException' "$err" || { cat "$err" >&2; exit 1; }
    fi
  fi
  echo "Retired $RELEASE_SHA from $TF_VAR_environment" >> "$GITHUB_STEP_SUMMARY"
  exit 0
fi

repo=$(aws ecr describe-repositories --repository-names token-ledger --query 'repositories[0].repositoryUri' --output text)
marker="/token-ledger/$TF_VAR_environment/releases/$RELEASE_SHA"

if [[ "$OPERATION" == rollback ]]; then
  digest=$(aws ssm get-parameter --name "$marker" --query 'Parameter.Value' --output text)
elif [[ "$OPERATION" == deploy ]]; then
  digest=$(aws ecr batch-get-image --repository-name token-ledger --image-ids "imageTag=$RELEASE_SHA" --query 'images[0].imageId.imageDigest' --output text)
  if [[ "$digest" == None ]]; then
    aws ecr get-login-password | docker login --username AWS --password-stdin "${repo%%/*}"
    docker load -i "$RUNNER_TEMP/verified/app.tar.gz"
    docker tag "token-ledger-ci-app:$RELEASE_SHA" "$repo:$RELEASE_SHA"
    # Concurrent releases to different environments may race on this immutable tag.
    docker push "$repo:$RELEASE_SHA" || echo 'Checking for an already published image'
    digest=$(aws ecr describe-images --repository-name token-ledger --image-ids "imageTag=$RELEASE_SHA" --query 'imageDetails[0].imageDigest' --output text)
  fi
else
  exit 2
fi
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
export TF_VAR_image="$repo@$digest"
tf=(terraform -chdir=infra/app)
"${tf[@]}" init -input=false -lockfile=readonly \
  -backend-config="bucket=$STATE_BUCKET" -backend-config="region=$AWS_REGION" \
  -backend-config="key=$TF_VAR_environment/terraform.tfstate" \
  -backend-config="dynamodb_table=token-ledger-state-locks" -backend-config="encrypt=true"
"${tf[@]}" plan -input=false -lock-timeout=5m -out="$RUNNER_TEMP/release.tfplan"
"${tf[@]}" apply -input=false -lock-timeout=5m "$RUNNER_TEMP/release.tfplan"
service="ledger-$TF_VAR_environment"
actual=$(aws ecs describe-services --cluster "$service" --services "$service" --query 'services[0].deployments[?status==`PRIMARY`].taskDefinition | [0]' --output text)
[[ "$actual" == "$("${tf[@]}" output -raw task_definition)" ]]
url=$("${tf[@]}" output -raw url)
curl -fsS --max-time 10 "$url/healthz" | jq -e '.status == "ok"'
curl -fsS --max-time 30 "$url/api/prices" | jq -e '.source == "live" and (.offers | length > 0)'
aws ssm put-parameter --name "$marker" --value "$digest" --type String --overwrite >/dev/null
echo "Released $RELEASE_SHA ($digest) to $TF_VAR_environment" >> "$GITHUB_STEP_SUMMARY"
