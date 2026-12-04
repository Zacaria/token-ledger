#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export PATH="$tmp:$PATH" AWS_LOG="$tmp/aws.log" RUNNER_TEMP="$tmp" GITHUB_STEP_SUMMARY="$tmp/summary"
export RELEASE_SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa TF_VAR_environment=production AWS_REGION=eu-west-1 OPERATION=retire
cat > "$tmp/aws" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$*" >> "$AWS_LOG"
case "$1 $2" in
  'ecs describe-services')
    printf '{"services":[{"deployments":[{"status":"PRIMARY","taskDefinition":"primary"},{"status":"ACTIVE","taskDefinition":"active"}],"networkConfiguration":{"awsvpcConfiguration":{"subnets":["subnet-1"],"securityGroups":["sg-1"],"assignPublicIp":"DISABLED"}}}]}\n' ;;
  'ecs describe-task-definition')
    if [[ "$*" == *'primary'* ]]; then schema=${SERVING:-ledger_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb}; else schema=ledger_dddddddddddddddddddddddddddddddddddddddd; fi
    jq -nc --arg s "$schema" '{taskDefinition:{containerDefinitions:[{name:"web",environment:[{name:"RELEASE_SCHEMA",value:$s}]}]}}' ;;
  'ssm get-parameters-by-path')
    jq -nc --arg s "${LAST:-cccccccccccccccccccccccccccccccccccccccc}" '{Parameters:[{Name:("/token-ledger/production/releases/"+$s),LastModifiedDate:2},{Name:"/token-ledger/production/releases/eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",LastModifiedDate:1}]}' ;;
  'ecs run-task') echo '{"tasks":[{"taskArn":"task-1"}],"failures":[]}' ;;
  'ecs wait') : ;;
  'ecs describe-tasks') jq -nc --argjson code "${EXIT_CODE:-0}" '{tasks:[{containers:[{name:"migrate",exitCode:$code}]}]}' ;;
  'ssm delete-parameter') touch "$RUNNER_TEMP/deleted" ;;
  'ssm get-parameter')
    if [[ "$*" == *'/preproduction/'* && "${OTHER:-absent}" == present ]]; then echo '{"Parameter":{}}'; elif [[ "$*" == *'/preproduction/'* && "${OTHER:-absent}" == error ]]; then echo 'AccessDeniedException' >&2; exit 254; else echo 'An error occurred (ParameterNotFound)' >&2; exit 254; fi ;;
  'ecr batch-delete-image') touch "$RUNNER_TEMP/image-deleted"; echo '{"imageIds":[{}],"failures":[]}' ;;
  'ecr describe-images') echo 'An error occurred (ImageNotFoundException)' >&2; exit 254 ;;
  *) echo "unexpected aws $*" >&2; exit 99 ;;
esac
EOF
chmod +x "$tmp/aws"
run_case() {
  : > "$AWS_LOG"; : > "$GITHUB_STEP_SUMMARY"
  rm -f "$tmp/deleted" "$tmp/image-deleted"
  set +e
  ./scripts/release.sh > "$tmp/output" 2>&1
  status=$?
  set -e
}
fail() { echo "FAIL: $*"; cat "$tmp/output"; exit 1; }
export SERVING="ledger_$RELEASE_SHA"
run_case
[[ $status != 0 ]] && ! grep -Eq 'run-task|delete-parameter|batch-delete-image' "$AWS_LOG" || fail serving
echo 'PASS serving schema refused'
unset SERVING; export LAST="$RELEASE_SHA"
run_case
[[ $status != 0 ]] && ! grep -Eq 'run-task|delete-parameter|batch-delete-image' "$AWS_LOG" || fail latest
echo 'PASS latest healthy schema refused'
unset LAST
run_case
[[ $status == 0 && -f "$tmp/deleted" && -f "$tmp/image-deleted" ]] || fail normal
grep 'ecs run-task' "$AWS_LOG" | grep -q 'ledger_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb' || fail 'missing serving keep'
grep 'ecs run-task' "$AWS_LOG" | grep -q 'ledger_cccccccccccccccccccccccccccccccccccccccc' || fail 'missing healthy keep'
echo 'PASS normal retirement'
export OTHER=present
run_case
[[ $status == 0 && -f "$tmp/deleted" && ! -f "$tmp/image-deleted" ]] || fail shared
echo 'PASS shared image retained'
export OTHER=error
run_case
[[ $status == 0 && -f "$tmp/deleted" && ! -f "$tmp/image-deleted" ]] || fail 'other environment check error'
grep -q 'could not check' "$tmp/output" || fail 'missing check error message'
echo 'PASS image retained when other environment cannot be checked'
unset OTHER; export EXIT_CODE=1
run_case
[[ $status != 0 && ! -f "$tmp/deleted" && ! -f "$tmp/image-deleted" ]] || fail 'migration failure'
echo 'PASS failed retire task retains resources'
