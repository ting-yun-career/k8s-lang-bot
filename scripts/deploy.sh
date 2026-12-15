#!/usr/bin/env bash
# Create the cluster if missing, build the images, deploy everything.
source "$(dirname "$0")/env.sh"

if ! docker info >/dev/null 2>&1; then
  systemctl --user start docker-desktop
  until docker info >/dev/null 2>&1; do sleep 3; done
fi
kind get clusters | grep -qx "$CLUSTER" || kind create cluster --config k8s/kind.yaml --wait 180s
kubectl config set-context "kind-$CLUSTER" --namespace=chatbot >/dev/null

# Gateway software. --server-side: its definitions are too large for a plain apply.
kubectl --context "kind-$CLUSTER" apply --server-side -f \
  "https://github.com/envoyproxy/gateway/releases/download/$GATEWAY_VERSION/install.yaml" >/dev/null
kubectl --context "kind-$CLUSTER" -n envoy-gateway-system rollout status deployment/envoy-gateway --timeout=600s

kubectl --context "kind-$CLUSTER" apply -k k8s/addons/metrics-server >/dev/null
kubectl --context "kind-$CLUSTER" -n kube-system rollout status deployment/metrics-server --timeout=600s

for app in backend frontend phoenix; do
  docker build --provenance=false -t "chatbot-$app:dev" "$app"
  kind load docker-image "chatbot-$app:dev" --name "$CLUSTER"
done

kubectl --context "kind-$CLUSTER" apply -f k8s/base/namespace.yaml
apply_secrets
kc apply -k k8s/overlays/local
kc rollout restart deployment/{backend,frontend,phoenix}
wait_rollout
set_phoenix_password
save_graph
kc wait gateway/chatbot --for=condition=Programmed --timeout=300s

cat <<END
Site    http://chatbot.localhost
Grafana http://grafana.chatbot.localhost
Phoenix http://phoenix.chatbot.localhost
END
