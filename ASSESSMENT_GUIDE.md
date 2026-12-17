# AccuKnox DevOps Trainee — Wisecow practical starter

This is an overlay for the official Apache-2.0 repository, not a replacement for its source or license. Run the instructions yourself and capture actual evidence. The application is available over HTTPS at the ingress, while service-to-pod traffic is HTTP. The lab uses a self-signed, explicitly trusted certificate; it is not public-CA production TLS.

## 1. Environment and repository

Use a dedicated Ubuntu 24.04 Linux VM (2+ vCPU and at least 4 GB RAM; 8 GB preferable) or an Ubuntu laptop. On AWS a small 1 GB instance is unsuitable for K3s plus Argo CD. AWS can incur charges; stop/delete unused resources. If using EC2, permit SSH only from your IP; you can test HTTPS locally on the VM without public inbound ports. Do not expose the Kubernetes API or Argo CD to the internet.

Install tools:

```bash
sudo apt update
sudo apt install -y git docker.io curl openssl python3 unzip
sudo systemctl enable --now docker
sudo docker version
git --version
python3 --version
```

Create your own EMPTY GitHub repository named `accuknox-wisecow` (no auto-generated README). The brief says both private and public; confirm with recruiter. These instructions assume public visibility. Because the repo is public, no credentials, certificate keys, or kubeconfig should ever be committed.

Clone the official repository; extract this ZIP into your home directory first:

```bash
cd ~
git clone https://github.com/nyrahul/wisecow.git accuknox-wisecow
cd accuknox-wisecow
git remote rename origin upstream
git remote add origin https://github.com/YOUR_USERNAME/accuknox-wisecow.git
cp -a ~/wisecow-starter/. .
python3 scripts/prepare_source.py
bash -n wisecow.sh
git diff -- wisecow.sh
```

Replace YOUR_USERNAME with your real GitHub username. Keep the original LICENSE, README and commit history. The source preparation script adds standard HTTP headers and byte length to the original fortune/cowsay response for reliable reverse-proxy handling. Check its diff.

## 2. Docker build and local test

```bash
sudo docker build -t wisecow:local .
sudo docker run -d --name wisecow-local -p 127.0.0.1:4499:4499 wisecow:local
sudo docker ps
curl -i --max-time 15 http://127.0.0.1:4499/
sudo docker logs wisecow-local
python3 scripts/application_health.py http://127.0.0.1:4499/
sudo docker rm -f wisecow-local
python3 scripts/application_health.py http://127.0.0.1:4499/
```

Expected: status 200 and cow ASCII art; the first health check reports UP and the second reports DOWN. The Docker image runs as non-root with fortune, cowsay, netcat and a writable workdir for the original FIFO.

## 3. Push code and publish image

Edit gitops/application.yaml, replacing REPLACE_ME with your GitHub username; if using another repo name, replace accuknox-wisecow too. The initial Kubernetes image placeholder will be replaced automatically by the workflow.

```bash
git status
git add .
git commit -m "Containerize Wisecow with Kubernetes, TLS, GitOps and monitoring"
git branch -M main
git push -u origin main
```

Use GitHub CLI or secure HTTPS credential management; never paste a token into a committed file or public screenshot. In GitHub > Actions, inspect the Build, test, publish and deploy run. It builds on pushes to main, performs an HTTP smoke test, pushes a commit-SHA image to GHCR and updates k8s/deployment.yaml with that tag. It uses GitHub's automatically supplied GITHUB_TOKEN. Its GitOps manifest commit does not trigger another push workflow. A branch rule that blocks bot pushes will need a suitably authorized release process; do not weaken existing production protections.

After the first run, open the GitHub Packages page for the package and its package settings; set visibility Public (only if the assessment is confirmed public). Repository visibility and package visibility are separate. A private package yields ImagePullBackOff unless the cluster is configured with a scoped registry credential. Do not store one in Git.

```bash
git pull --ff-only origin main
grep 'image:' k8s/deployment.yaml
```

Expected: ghcr.io/<lowercase-owner>/accuknox-wisecow:<40-character commit SHA>. Confirm it in the registry.

## 4. Kubernetes (K3s) and baseline deployment

On the dedicated VM, follow the official K3s installation guide. Download and review the installer before running.

```bash
curl -fsSL https://get.k3s.io -o /tmp/install-k3s.sh
less /tmp/install-k3s.sh
sudo sh /tmp/install-k3s.sh
sudo kubectl get nodes
sudo kubectl get ingressclass
sudo kubectl -n kube-system get pods
sudo kubectl create namespace wisecow
sudo kubectl -n wisecow apply -f k8s/deployment.yaml -f k8s/service.yaml
sudo kubectl -n wisecow rollout status deployment/wisecow --timeout=180s
sudo kubectl -n wisecow get pods,svc -o wide
sudo kubectl -n wisecow port-forward service/wisecow 8080:80
```

Keep port-forward active and in another terminal run:
```bash
curl -i --max-time 15 http://127.0.0.1:8080/
```

Expected: two Running/Ready pods and ClusterIP service mapping port 80 to container port 4499. Stop this port-forward with Ctrl+C after testing.

## 5. TLS with Traefik

K3s includes Traefik by default; check installation in step 4. Generate a lab-only certificate with a SAN. Do not commit keys.

```bash
mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes -days 30 \
  -keyout certs/tls.key -out certs/tls.crt \
  -subj '/CN=wisecow.test' -addext 'subjectAltName=DNS:wisecow.test'
chmod 600 certs/tls.key
sudo kubectl -n wisecow create secret tls wisecow-tls \
  --cert=certs/tls.crt --key=certs/tls.key
sudo kubectl -n wisecow apply -f k8s/ingress.yaml
sudo kubectl -n wisecow get ingress
sudo kubectl -n kube-system port-forward svc/traefik 8443:443
```

In another terminal:

```bash
curl --cacert certs/tls.crt \
  --resolve wisecow.test:8443:127.0.0.1 \
  -i https://wisecow.test:8443/
```

Expected: valid certificate verification and HTTP 200 with cow art. To run the Python checker against HTTPS, add `127.0.0.1 wisecow.test` to /etc/hosts on the test machine, keep the port-forward active, and run:

```bash
python3 scripts/application_health.py https://wisecow.test:8443/ --ca-file certs/tls.crt
```

You may also use an SSH tunnel from your laptop to the VM's local port-forward and test with the public certificate copied to your laptop. Do not copy the key. For public production TLS, use a real DNS name and a public CA (e.g. cert-manager/ACME), not the lab .test hostname. TLS terminates at ingress.

## 6. Automated continuous deployment with Argo CD

This is pull-based deployment: GitHub updates Git; Argo CD inside the cluster reads Git and applies desired state. The Kubernetes API is never exposed to GitHub.

```bash
sudo kubectl create namespace argocd
sudo kubectl apply -n argocd --server-side --force-conflicts \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
sudo kubectl -n argocd get pods
# Wait for Argo CD pods and controllers to be ready, then:
sudo kubectl apply -f gitops/application.yaml
sudo kubectl -n argocd get applications
sudo kubectl -n wisecow get pods
```

Demo a real new release:
```bash
git pull --ff-only origin main
echo "CI/CD demonstration: $(date -u +%FT%TZ)" >> ASSESSMENT_GUIDE.md
git add ASSESSMENT_GUIDE.md
git commit -m "Demonstrate automated deployment"
git push origin main
```

Watch the workflow finish and allow Argo CD a few minutes to reconcile. Then run:
```bash
sudo kubectl -n argocd get application wisecow
sudo kubectl -n wisecow rollout status deployment/wisecow --timeout=180s
sudo kubectl -n wisecow get deployment wisecow -o jsonpath='{.spec.template.spec.containers[0].image}'; echo
sudo kubectl -n wisecow get pods
```

Expected: Argo CD application Synced/Healthy, deployment image matching new GitHub build SHA, and updated Ready pods. Don't manually apply deployment after this push: automatic rollout is the challenge evidence. The first rollout could finish before Argo picks up the new commit; verify the actual SHA.

## 7. Problem statement 2 — two Python scripts

System health monitor:
```bash
python3 scripts/system_health.py --log system-health.log
python3 scripts/system_health.py --cpu 0 --memory 0 --disk 0 --processes 0
```
It measures CPU over one second, available memory, specified filesystem usage, total processes, and reports top processes. Default thresholds: 80% CPU/RAM/disk and 300 processes. Exit 0 normal, 1 alert, 2 collection error. A deliberate low-threshold test produces alerts. Optional cron:
```text
*/5 * * * * /usr/bin/python3 /home/YOUR_LINUX_USER/accuknox-wisecow/scripts/system_health.py --log /home/YOUR_LINUX_USER/system-health.log
```
Add with crontab -e after replacing username/path.

Application health checker:
```bash
# With the service port-forward running:
python3 scripts/application_health.py http://127.0.0.1:8080/
python3 scripts/application_health.py http://127.0.0.1:8080/ --interval 10
# Stop the port-forward and test:
python3 scripts/application_health.py http://127.0.0.1:8080/
```
It follows redirects and classifies final 2xx as UP, other HTTP status/timeout/connection/TLS errors as DOWN. Single-check exit 0 for UP, 1 for DOWN. It reports timing and UTC timestamp; this measures HTTP availability, not semantic correctness or historical uptime percentage.

## 8. Submission evidence

Capture YOUR actual terminal or UI screenshots:
1. GitHub repository file tree: original source/license, Dockerfile, k8s, gitops, scripts, .github/workflows.
2. Docker build result, docker ps, HTTP 200 response.
3. kubectl get nodes, pods and service.
4. Successful CI smoke test and GHCR image tagged by SHA.
5. HTTPS request with certificate verification, ingress, TLS secret name (no secret data).
6. Argo CD Synced/Healthy and new SHA after a push.
7. System health normal + alert and application checker UP + DOWN outputs.

Submit repository URL and brief architecture/README, evidence and instructions. Report any uncompleted challenge transparently.

Troubleshooting:
- Docker fortune/cowsay not found: /usr/games PATH, packages and source patch.
- ImagePullBackOff: inspect kubectl -n wisecow describe pod NAME; check package public/auth, image path/tag.
- CrashLoopBackOff: kubectl -n wisecow logs NAME --previous.
- 404/502: check ingress class/hostname, service selectors, endpoints and source HTTP framing.
- Cert error: use SAN hostname and --cacert; do not bypass TLS verification.
- Argo OutOfSync: validate repository URL/visibility, main branch, k8s path and manifests.
- For cleanup in the dedicated VM, delete Argo application, then namespace wisecow; delete or stop the VM only when you are ready and have saved submission evidence.

References:
- https://github.com/nyrahul/wisecow
- https://docs.k3s.io/quick-start
- https://kubernetes.io/docs/concepts/services-networking/ingress/
- https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images
- https://argo-cd.readthedocs.io/en/stable/getting_started/
- https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/
