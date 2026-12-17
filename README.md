# Wisecow | AccuKnox DevOps Trainee Assessment

**Candidate:** Srinivasu Polamuri  
**Repository:** [srinivasupolamuri/accuknox-wisecow](https://github.com/srinivasupolamuri/accuknox-wisecow)

## Overview

I containerized the upstream Wisecow Bash application and deployed it on a single-node K3s cluster running on an Ubuntu EC2 instance. The release workflow builds and tests a Docker image, publishes it to GitHub Container Registry (GHCR), and updates the Kubernetes manifest with the commit SHA. Argo CD then reconciles the cluster with Git. HTTPS is handled by Traefik using a Kubernetes TLS Secret.

For the second problem statement, I selected system health monitoring and application health checking using Python's standard library.

## Architecture

## Project Architecture

```mermaid
flowchart TD
    A[Developer] -->|Git Push| B[GitHub Repository]
    B --> C[GitHub Actions - CI]

    C --> D[Docker Build and Smoke Test]
    D -->|Publish Image| E[GitHub Container Registry]
    C -->|Update Image Tag| F[Kubernetes Manifest in GitHub]

    subgraph AWS["AWS EC2 - Ubuntu Server"]
        subgraph K3S["K3s Kubernetes Cluster"]
            G[Argo CD - Continuous Deployment]
            H[Wisecow Deployment]
            I[Wisecow Pod 1]
            J[Wisecow Pod 2]
            K[ClusterIP Service - Port 80]
            L[Traefik Ingress Controller]
            M[Kubernetes TLS Secret]

            G -->|Automatic Sync| H
            H --> I
            H --> J
            L --> K
            K --> I
            K --> J
            M --> L
        end

        N[Python System Health Monitor]
        O[Python Application Health Checker]
        O --> K
    end

    F -->|GitOps Synchronization| G
    E -->|Pull Container Image| H
    P[User Browser] -->|HTTPS via SSH Tunnel| L
```

| Layer | Implementation |
|---|---|
| Container | Ubuntu 24.04, fortune, cowsay, OpenBSD netcat; non-root user; port 4499 |
| Cluster | K3s on AWS EC2 |
| Workload | Deployment, two replicas, HTTP readiness/liveness probes |
| Service | ClusterIP, port 80 to container port 4499 |
| HTTPS | Traefik Ingress, hostname `wisecow.test`, self-signed lab certificate |
| CI | GitHub Actions, Docker smoke test, GHCR, commit-SHA image tags |
| CD | Argo CD automated synchronization with self-healing |
| Monitoring | Linux resource thresholds and HTTP availability scripts |

## Repository layout

```text
.github/workflows/ci-cd.yaml
k8s/deployment.yaml
k8s/service.yaml
k8s/ingress.yaml
gitops/application.yaml
scripts/prepare_source.py
scripts/system_health.py
scripts/application_health.py
Dockerfile
wisecow.sh
ASSESSMENT_GUIDE.md
LICENSE
```

The original project is [nyrahul/wisecow](https://github.com/nyrahul/wisecow), licensed under Apache-2.0. I retained its fortune/cowsay logic and added standard HTTP response framing so the application works reliably through an ingress. The later release added a visible Wisecow heading to demonstrate a real automatic update.

## Reproducing the deployment

The full bootstrap procedure is in [ASSESSMENT_GUIDE.md](ASSESSMENT_GUIDE.md). The following commands assume Docker, Python, Git, OpenSSL and K3s are available on the Linux host, and the workflow has already published a valid image tag.

```bash
git clone https://github.com/srinivasupolamuri/accuknox-wisecow.git
cd accuknox-wisecow

sudo docker build -t wisecow:local .
sudo docker run -d --name wisecow-local -p 127.0.0.1:4499:4499 wisecow:local
curl -i --max-time 15 http://127.0.0.1:4499/
```

Deploy to K3s:

```bash
sudo kubectl create namespace wisecow
sudo kubectl -n wisecow apply -f k8s/deployment.yaml -f k8s/service.yaml
sudo kubectl -n wisecow rollout status deployment/wisecow --timeout=180s
sudo kubectl -n wisecow get pods,svc
```

Create a lab certificate and configure the ingress:

```bash
mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes -days 30 \\
  -keyout certs/tls.key -out certs/tls.crt \\
  -subj '/CN=wisecow.test' -addext 'subjectAltName=DNS:wisecow.test'
chmod 600 certs/tls.key
sudo kubectl -n wisecow create secret tls wisecow-tls \\
  --cert=certs/tls.crt --key=certs/tls.key
sudo kubectl -n wisecow apply -f k8s/ingress.yaml
sudo kubectl -n kube-system port-forward svc/traefik 9443:443
```

Keep port forwarding active; from a second terminal on the EC2 host:

```bash
curl --cacert certs/tls.crt \\
  --resolve wisecow.test:9443:127.0.0.1 \\
  -i https://wisecow.test:9443/
```

For browser testing, an SSH local tunnel forwards laptop port 9443 to the EC2 host's loopback port 9443. Map `wisecow.test` to `127.0.0.1` on the laptop. Trust only the verified public lab certificate locally; remove that trust after testing. No publicly reachable application URL is provided.

## Continuous integration and deployment

On a push to main, the workflow validates the source, builds the image, checks the response for cowsay HTML, publishes to GHCR, and commits the new image reference to the deployment manifest. It uses the built-in GitHub token. Argo CD pulls changes from main and automatically deploys the new desired state. This avoids exposing the Kubernetes API or storing its administrator credentials in GitHub.

After installing Argo CD as described in the guide:

```bash
sudo kubectl apply -f gitops/application.yaml
sudo kubectl -n argocd get applications
sudo kubectl -n wisecow get deployment wisecow -o jsonpath='{.spec.template.spec.containers[0].image}'; echo
```

During the demonstration, the original image tag began with `c66df41d`. A change to the application heading produced commit `39bc94b`, and the cluster subsequently used an image tagged `39bc94bc857f...`. The rollout completed successfully and the updated heading appeared through HTTPS. Argo CD reported Synced and Healthy.

## Python automation

### System health monitor (Objective 1)

Samples CPU usage from /proc/stat, calculates memory pressure from MemAvailable, checks disk usage and process count, and lists the top CPU-consuming processes. Default thresholds are 80% for CPU, memory and disk and 300 processes. Logs are optional.

```bash
python3 scripts/system_health.py --log system-health.log
python3 scripts/system_health.py --cpu 0 --memory 0 --disk 0 --processes 0
```

The second command is a deliberate low-threshold test, not an actual resource overload.

### Application health checker (Objective 4)

Checks the final HTTP status after redirects, reports UP for 2xx, and DOWN for HTTP errors, timeout, connection failure or certificate validation failure. It supports periodic checks and custom CA certificates.

```bash
SERVICE_IP=$(sudo kubectl -n wisecow get svc wisecow -o jsonpath='{.spec.clusterIP}')
python3 scripts/application_health.py "http://$SERVICE_IP/"
python3 scripts/application_health.py "http://$SERVICE_IP/" --interval 10
# Controlled negative test: stop only the standalone Docker test container.
sudo docker stop wisecow-local
python3 scripts/application_health.py http://127.0.0.1:4499/
```

## Observed test results (17 Dec 2026)

| Test | Observed result |
|---|---|
| Docker build and local smoke test | Successful; HTTP 200 |
| GitHub Actions | Successful run in 26 seconds |
| Deployment | Two ready pods; zero restarts in the captured verification |
| HTTPS | HTTP/2 200 with explicit certificate validation |
| GitOps | Synced/Healthy; image tag changed and rollout completed |
| System monitor | CPU 3.0%, memory 26.0%, disk 20.7%, 229 processes |
| Alert test | All four deliberately lowered thresholds triggered alerts |
| Application UP and DOWN | HTTP 200 and connection refused reported correctly |
| Continuous HTTP check | Five successful checks, 18-20 ms on the EC2 host |
| Browser | Updated heading and rotating quotes; local certificate warning resolved |

## Limitations and security

This is a practical single-node lab, not a production HA deployment. TLS terminates at Traefik; traffic from ingress to pods is HTTP. The certificate is self-signed, valid for the configured lab hostname, and must be explicitly trusted; it is not a public CA certificate. The application health check measures HTTP availability, not business logic or a long-term SLA. The private TLS key, kubeconfig, SSH key and logs must stay out of version control. For production, I would use a managed multi-node cluster, trusted ACME certificate, stricter access policies, pinned dependency versions, and persistent monitoring.

## References

- Upstream source: https://github.com/nyrahul/wisecow
- K3s: https://docs.k3s.io/quick-start
- Kubernetes Ingress: https://kubernetes.io/docs/concepts/services-networking/ingress/
- GitHub Actions package publishing: https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images
- Argo CD automatic sync: https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/
