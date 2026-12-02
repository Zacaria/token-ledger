#!/usr/bin/env bash
# Called only by the manual environment-protected release job.
set -euo pipefail
[[ "$RELEASE_SHA" =~ ^[0-9a-f]{40}$ ]]
[[ "$TF_VAR_environment" == production || "$TF_VAR_environment" == preproduction ]]
export TF_VAR_release_sha="$RELEASE_SHA" TF_VAR_region="$AWS_REGION"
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
