# Amazon EKS Architecture & Networking — Explained

> **Source:** [What is Amazon EKS?](https://docs.aws.amazon.com/eks/latest/userguide/what-is-eks.html) · AWS Documentation · n.d. (continuously updated)  
> **Related sources used:**  
> - [Amazon EKS architecture](https://docs.aws.amazon.com/eks/latest/userguide/eks-architecture.html)  
> - [EKS Control Plane (Best Practices)](https://docs.aws.amazon.com/eks/latest/best-practices/control-plane.html)  
> - [Manage compute resources by using nodes](https://docs.aws.amazon.com/eks/latest/userguide/eks-compute.html)  
> - [Automate cluster infrastructure with EKS Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/automode.html)  
> - [Amazon EKS Best Practices Guide — Introduction](https://docs.aws.amazon.com/eks/latest/best-practices/introduction.html)  
> - [Amazon VPC CNI (Best Practices)](https://docs.aws.amazon.com/eks/latest/best-practices/vpc-cni.html)  
> - [Optimizing IP Address Utilization (Best Practices)](https://docs.aws.amazon.com/eks/latest/best-practices/ip-opt.html)  
> - [Prefix Mode for Linux (Best Practices)](https://docs.aws.amazon.com/eks/latest/best-practices/prefix-mode-linux.html)  
> - [View Amazon EKS networking requirements for VPC and subnets](https://docs.aws.amazon.com/eks/latest/userguide/network-reqs.html)  
> - [Route internet traffic with AWS Load Balancer Controller](https://docs.aws.amazon.com/eks/latest/userguide/aws-load-balancer-controller.html)  
> **Access notes:** All pages above were fetchable without authentication at the time of writing.  
> **Reading time:** ~110 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

This note combines multiple AWS docs pages. I’ll retell them **in turn**, then unify them into one mental model with diagrams and worked examples.

### Doc 1 — “What is Amazon EKS?”

**📄 From the source:** Amazon Elastic Kubernetes Service (**EKS**) is AWS’s **fully managed Kubernetes** offering. The main value proposition is: you run Kubernetes workloads without having to install/operate the Kubernetes control plane yourself. EKS positions itself as AWS’s “premier platform for running Kubernetes” in AWS and also in customer environments via **EKS Anywhere** and **EKS Hybrid Nodes**.

**📄 From the source:** AWS describes two “modes”:
- **EKS standard**: AWS manages the **Kubernetes control plane** for your cluster.
- **EKS Auto Mode**: AWS expands management to also manage the **data plane** (nodes), plus built-in capabilities like networking/load balancing/DNS/storage/GPU support.

**📄 From the source:** EKS integrates with AWS identity and security features (IAM, etc.), supports multiple management interfaces (Console, CLI, APIs, IaC), and supports many AWS storage options (EBS/EFS/S3/FSx, typically via CSI drivers). EKS is **Kubernetes-conformant**, so Kubernetes apps and tooling should work.

**📄 From the source:** Pricing is layered:
- You pay EKS fees (cluster, version support tier, Auto Mode, Hybrid Nodes), and
- You also pay for the AWS resources you run (EC2, EBS, VPC, load balancers, public IPv4, etc.).
AWS calls out a specific network cost: **control plane ↔ worker node** traffic uses requester-managed network interfaces in *your* VPC; AWS absorbs transfer cost on the control plane side, but you pay standard data transfer rates on the customer side.

### Doc 2 — “Amazon EKS architecture”

**📄 From the source:** EKS follows the standard Kubernetes architecture, but adds AWS-specific design choices.

**📄 From the source (control plane):**
- Each EKS cluster gets its own “unique Kubernetes control plane” (isolation between clusters/accounts).
- The control plane is spread across Availability Zones for resilience: at least **two API server instances** and **three etcd instances across three AZs**.
- EKS monitors and adjusts control plane instances for performance and replaces unhealthy instances.

**📄 From the source (compute / data plane options):** EKS clusters run Pods on nodes, and EKS supports multiple node types:
- **EKS Auto Mode**
- **AWS Fargate** (serverless pods, no node management)
- **Karpenter** (node autoscaler / provisioning)
- **Managed node groups** (AWS-managed EC2 node groups)
- **Self-managed nodes** (you manage EC2)
- **EKS Hybrid Nodes** (on-prem/edge nodes)

**📄 From the source:** By default, Pods are standard containers sharing the node’s Linux kernel; optionally, **Nitro Sandboxes** can run selected pods inside hardware-isolated micro-VMs (per pod via a runtime class).

**📄 From the source:** EKS also offers “EKS Capabilities” where AWS installs Kubernetes APIs/CRDs in your cluster but runs controllers/components in AWS-managed infrastructure (separate from your cluster) and manages their lifecycle.

### Doc 3 — “EKS Best Practices Guide — Introduction”

**📄 From the source:** AWS’s EKS Best Practices Guide is focused on **day-2 operations** (operating a cluster after it exists) and is published to GitHub so AWS can iterate quickly.

**📄 From the source:** It spans multiple domains (security, reliability, autoscaling with Karpenter/cluster-autoscaler/Auto Mode, networking, scalability, upgrades/rollback, cost optimization, Windows, hybrid, AI/ML).

### Doc 4 — “EKS Control Plane (Best Practices)”

**📄 From the source:** EKS is Kubernetes-conformant and AWS automatically manages control plane availability/scaling and replaces unhealthy control plane nodes.

**📄 From the source (control plane composition and HA):**
- The EKS-managed control plane runs inside an AWS-managed VPC.
- API server nodes run (including API server, scheduler, `kube-controller-manager`) in an autoscaling group, with a **minimum of 2 nodes** in distinct AZs.
- etcd runs across AZs; API servers and etcd run in private subnets; there’s a NAT gateway in each AZ.
- The Kubernetes API endpoint is fronted by an **NLB** to load balance API servers.
- EKS also provisions **two ENIs in different AZs** to facilitate communication to your worker nodes (these show up in your VPC as requester-managed ENIs).
- You can expose the Kubernetes API via a **public endpoint**, a **VPC/private endpoint**, or both.

**📄 From the source (monitoring):** Kubernetes control plane metrics are exposed at `/metrics`. AWS suggests monitoring API server and etcd metrics (examples: `apiserver_request_total`, `apiserver_request_duration_seconds*`, `etcd_request_duration_seconds*`).

**📄 From the source (a sharp edge):** If `etcd_mvcc_db_total_size_in_use_in_bytes` exceeds the database quota, etcd enters a “no space” alarm and stops accepting writes, making the cluster effectively **read-only** for mutating operations (creating pods, scaling deployments, etc.). AWS distinguishes this from the physical file size metric (`apiserver_storage_size_bytes`), which doesn’t enforce the quota.

**📄 From the source (authn):** EKS supports bearer/service-account tokens and IAM authentication (a webhook token auth flow where an exec plugin/CLI produces a signed token for AWS IAM). AWS mentions the `aws-auth` ConfigMap, and suggests having a “break glass” cluster-admin service account in case access is lost.

**📄 From the source (admission webhooks):** Overly broad or poorly configured admission webhooks can destabilize the control plane (by blocking critical operations). AWS warns against “catch-all” rules and recommends fail-open with a timeout shorter than 30s.

**📄 From the source (endpoint connectivity reality):** During control plane scaling/patching, API server instances can be replaced. The cluster endpoint FQDN may resolve to new IPs; due to client-side DNS caching and TTL behavior (AWS notes a 60s TTL in AWS-managed Route 53 zones), clients can use stale IPs briefly. AWS recommends DNS re-resolution, retries with backoff + jitter, and setting client timeouts.

**📄 From the source (large clusters):** AWS calls out practical issues:
- >1000 Services can see latency issues with `kube-proxy` in iptables mode; a mitigation is switching `kube-proxy` to nftables mode.
- EC2 API request throttling can occur if the CNI is frequently allocating pod IPs or nodes are scaling frequently; mitigations include caching IPs and using larger instances to reduce scaling events.

### Doc 5 — “Manage compute resources by using nodes”

**📄 From the source:** A Kubernetes node runs:
- a container runtime
- `kubelet` (keeps containers healthy, manages pods)
- `kube-proxy` (programs node networking rules)

**📄 From the source:** One EKS cluster can mix multiple compute options (Auto Mode-managed nodes, managed node groups, self-managed, Fargate, Hybrid Nodes).

**📄 From the source:** AWS provides a comparison table for node options (Auto Mode vs managed node groups vs Hybrid Nodes), including:
- whether you manage EC2 instances and OS patching yourself,
- whether you can SSH (Auto Mode: no),
- whether you can use a custom AMI/CNI (Auto Mode: no),
- support for Windows (Auto Mode: no),
- security group per pod support (managed nodes: yes for Linux; Auto Mode: no),
- and pricing model differences (Auto Mode adds an additional fee on top of EC2).

### Doc 6 — “Automate cluster infrastructure with EKS Auto Mode”

**📄 From the source:** Auto Mode extends AWS management to “cluster infrastructure” (data plane): compute autoscaling, pod/service networking, application load balancing, DNS, block storage, GPU support, and more.

**📄 From the source:** Auto Mode’s framing is “treat nodes like appliances”:
- picks AWS-managed AMIs (Bottlerocket variants),
- hardened (SELinux enforcing, read-only root FS),
- **no SSH/SSM access**,
- automatically handles Spot interruption notices and health events,
- enforces a maximum node lifetime of **21 days** (configurable downwards) and replaces nodes to keep software up-to-date,
- upgrades respect Pod Disruption Budgets (PDBs) and NodePool/NodeClass disruption budgets.

**📄 From the source:** Auto Mode integrates with AWS services (EC2/EBS/ELB) and aims to be cost-efficient: terminates unused instances, consolidates workloads, and tries to match compute choices to workload requirements via NodePools/NodeClasses.

**📄 From the source:** Auto Mode also includes Nitro Sandbox support with minimal configuration (set `runtimeClassName` for sandboxed pods). It calls out a minimum Kubernetes version requirement for existing Auto Mode clusters to run sandbox pods.

### Doc 7 — “View Amazon EKS networking requirements for VPC and subnets”

**📄 From the source:** When creating an EKS cluster you pick:
- 1 VPC
- at least **two subnets in different AZs**

**📄 From the source (VPC requirements):**
- Your VPC/subnets must have enough IPs for nodes, pods, and other resources.
- You can update a cluster’s subnets and security groups after creation (with constraints: new subnets must be in the same AZ set as originally chosen).
- You can associate additional IPv4 CIDR blocks with the VPC; after association, the control plane may take **up to ~1 hour** to recognize it for some `kubectl` commands that rely on the kubelet API (`kubectl exec`, `logs`, `port-forward`, etc.).
- Avoid CIDR overlaps between the **cluster service CIDR** and other connected VPC CIDRs; overlaps can cause unpredictable routing and failures.
- VPC must have DNS hostnames + DNS resolution enabled; changing those settings can break node authorization and lead to `NotReady` nodes (AWS recommends replacing nodes after such changes).
- Depending on cluster configuration, your VPC may need **VPC endpoints (PrivateLink)** to reach AWS services from private subnets.
- If using customer-routed control plane egress, cluster subnets must support egress to endpoints the control plane calls (webhook backends, OIDC providers, etc.).

**📄 From the source (subnet requirements):**
- When you create/update a cluster, EKS creates **2–4 ENIs** in your specified subnets; these enable:
  - control plane ↔ VPC communication,
  - data plane traffic between control plane and worker nodes,
  - and Kubernetes features that talk to the kubelet API (again: `exec`, `logs`, `port-forward`, etc.).
- The selected cluster subnets must have at least **6 IPs** available each; AWS recommends **at least 16 IPs**.
- Nodes/pods can run in subnets other than the original cluster subnets, as long as those subnets meet requirements.
- For nodes in private subnets without NAT/egress-only, you may need VPC endpoints (ECR, ELB, CloudWatch, STS, S3, OIDC endpoint for IRSA, etc.).
- Load balancer subnet tagging conventions:
  - `kubernetes.io/role/internal-elb=1` for private
  - `kubernetes.io/role/elb=1` for public
- An older `kubernetes.io/cluster/<name>=shared` subnet tag was used historically and is required only for older controller versions (AWS notes AWS Load Balancer Controller ≤ 2.1.1).

**📄 From the source:** The page includes an “IP family” compatibility table (IPv4 vs IPv6 vs dual-stack endpoints) and notes dual-stack endpoint introductions (Aug/Oct 2024) for EKS API endpoints and OIDC issuer URLs.

### Doc 8 — “Amazon VPC CNI (Best Practices)”

**📄 From the source:** EKS cluster networking is implemented through the **Amazon VPC CNI plugin** (VPC CNI). The key behavior: Kubernetes Pods can get IP addresses that are **first-class VPC IPs** (visible to VPC tools like flow logs).

**📄 From the source:** VPC CNI has two components:
- **CNI binary**: runs on the node filesystem and is invoked by `kubelet` when pods are added/removed; it wires pod networking.
- **`ipamd`**: a node-local, long-running IP address management daemon; it manages ENIs and maintains a “warm pool” of available **secondary IPs** or **prefixes**.

**📄 From the source:** In the default **secondary IP mode**, `ipamd`:
- allocates a warm pool of secondary IPs on the node’s primary ENI,
- can attach secondary ENIs and allocate IPs on them as needed,
- continues until the instance hits its ENI and IP-per-ENI limits.

**📄 From the source:** Warm pool sizing is controlled by environment variables on the `aws-node` DaemonSet:
- `WARM_ENI_TARGET`
- `WARM_IP_TARGET`
- `MINIMUM_IP_TARGET`

**📄 From the source:** When a pod is deleted, its IP sits in a **30-second cooldown cache** before returning to the warm pool, to avoid premature reuse while kube-proxy updates iptables rules.

**📄 From the source:** Pod density is constrained by EC2 per-instance ENI/IP limits. AWS provides a simple formula for maximum pods in secondary IP mode:

`(Number of network interfaces for the instance type * (the number of IP addresses per network interface - 1)) + 2`

AWS notes the `+2` accounts for host-networking pods like `kube-proxy` and the VPC CNI itself, which must run on every node.

**📄 From the source:** AWS recommends using managed add-ons for VPC CNI (drift prevention can overwrite some fields every 15 minutes; AWS notes the warm-pool env vars are not EKS-managed fields and thus are preserved). It also calls out security posture considerations: privileged access requirements, `NET_ADMIN`, IAM permissions (`AmazonEKS_CNI_Policy` for IPv4), and suggests using a separate IAM role for the CNI (so the CNI doesn’t inherit the broader node instance profile permissions).

### Doc 9 — “Optimizing IP Address Utilization (Best Practices)”

**📄 From the source:** Because the VPC CNI assigns VPC IPs to pods, EKS can consume lots of IP addresses quickly. AWS suggests optimizing both:
- VPC/subnet-level capacity (to avoid exhaustion), and
- node-level pod density (to improve compute efficiency).

**📄 From the source:** A key node-level lever is **prefix delegation**, which assigns prefixes to ENIs to increase IPs per ENI and increase pod density.

**📄 From the source:** To mitigate IPv4 exhaustion, AWS recommends:
- **IPv6 adoption** as the preferred long-term solution (large address space; AWS calls out `/56` VPC and `/64` IPv6 subnets as fixed sizing and gives the “\(2^{64}\)” address figure for a `/64`),
- or, for IPv4, VPC design approaches like adding secondary CIDRs and using **custom networking** (AWS mentions RFC6598 shared address space `100.64.0.0/10` as a recommended secondary CIDR choice in many orgs).

**📄 From the source:** AWS calls out that EKS can create up to **4** ENIs (sometimes called “X-ENIs” in AWS docs) to communicate with the control plane; during upgrades, new ones are created and old ones removed. AWS recommends at least **/28** subnets (16 IPs) for subnets associated with an EKS cluster.

**📄 From the source:** If subnets are tight, tune warm pool settings (`WARM_IP_TARGET`, `MINIMUM_IP_TARGET`, `WARM_ENI_TARGET`), but AWS warns this is a temporary lever and misconfiguration can harm cluster operation; also, setting warm targets too low can increase EC2 API calls and trigger throttling.

**📄 From the source:** AWS describes “enhanced subnet discovery”: tag additional subnets with `kubernetes.io/role/cni=1`, enable `ENABLE_SUBNET_DISCOVERY=true` in VPC CNI (default since 1.18.0), and the CNI can allocate ENIs from newly discoverable subnets.

### Doc 10 — “Prefix Mode for Linux (Best Practices)”

**📄 From the source:** In **prefix mode**, the VPC CNI assigns IPv4 or IPv6 prefixes to ENIs instead of individual secondary IP addresses, increasing pod density. For IPv4, it uses `/28` prefixes (16 IPs) when `ENABLE_PREFIX_DELEGATION=true`. For IPv6 clusters, prefix mode is enabled by default (AWS mentions `/80` IPv6 prefixes).

**📄 From the source:** Important accounting rule: each assigned prefix counts as “one IP” against the instance’s **IP addresses per ENI** limit. Example from AWS: if an instance supports 10 IPv4 addresses per ENI (like `c5.large`), each ENI has 1 primary IP; if there are no secondary IPs, you can assign up to 9 prefixes to that ENI.

**📄 From the source:** Warm pool controls add `WARM_PREFIX_TARGET` in prefix mode. AWS notes that `WARM_IP_TARGET` and `MINIMUM_IP_TARGET` override `WARM_PREFIX_TARGET` if set.

**📄 From the source:** Operational guidance:
- Prefix assignment may fail in fragmented subnets if there aren’t contiguous free `/28` blocks; AWS recommends subnet reservations or new subnets to avoid fragmentation.
- Kubelet `max-pods` defaults are set for secondary IP mode; to fully realize prefix mode pod density you may need to override `max-pods` and set `--use-max-pods=false`.
- Avoid downgrading VPC CNI below 1.9.0 after enabling prefix mode; switching modes typically requires replacing nodes.

### Doc 11 — “Route internet traffic with AWS Load Balancer Controller”

**📄 From the source:** The **AWS Load Balancer Controller (LBC)** is the recommended controller that provisions AWS Elastic Load Balancers for Kubernetes resources:
- Watches `Ingress` and creates an **Application Load Balancer (ALB)**.
- Watches `Service` of type `LoadBalancer` and creates a **Network Load Balancer (NLB)**.
- Supports the Kubernetes `Gateway` API (ALB) for LBC version 2.14.0+.

**📄 From the source:** Behavior is configured via Kubernetes annotations.

**📄 From the source:** If you don’t install the AWS Load Balancer Controller, Kubernetes can fall back to the legacy AWS cloud provider which creates Classic Load Balancers; AWS recommends installing LBC instead.

**📄 From the source:** With LBC 2.5+, LBC becomes the default for `Service type: LoadBalancer` by mutating new Services to set `spec.loadBalancerClass=service.k8s.aws/nlb` (configurable via Helm value `enableServiceMutatorWebhook=false` to revert defaulting).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Amazon EKS** | AWS-managed Kubernetes control plane (and optionally data plane via Auto Mode) for running Kubernetes clusters on AWS. |
| **Kubernetes** | Open-source container orchestration system; here it’s the API + control plane + scheduling model that EKS runs (upstream-compatible). |
| **Cluster** | A logical Kubernetes deployment: control plane + one or more worker nodes (data plane) running pods. |
| **Control plane** | Kubernetes components that store cluster state and make decisions (API server, scheduler, controllers, etcd). In EKS, AWS manages it. |
| **Data plane** | Where workloads actually run: worker nodes and pods. In EKS, you can manage it yourself, or delegate some/all to AWS (Auto Mode/Fargate). |
| **kube-apiserver (API server)** | The front door to Kubernetes state, handles REST requests (kubectl, controllers) and persists state via etcd. |
| **etcd** | Distributed key-value store used by Kubernetes for durable cluster state. |
| **kube-scheduler** | Control plane component that assigns pods to nodes based on resource/constraints. |
| **kube-controller-manager** | Runs controllers (reconcilers) that drive actual state toward desired state. |
| **kubectl** | CLI that talks to kube-apiserver to create/read/update Kubernetes objects and execute operations like `exec` or `logs`. |
| **Node** | A machine (EC2 VM or on-prem) that runs pods; runs kubelet and kube-proxy. |
| **Pod** | Smallest deployable unit in Kubernetes; one or more containers sharing a network namespace. |
| **kubelet** | Node agent that runs pods and invokes the CNI plugin to attach networking. |
| **kube-proxy** | Node component that programs networking rules for Kubernetes Services (iptables/nftables). |
| **Availability Zone (AZ)** | Independent failure domain within an AWS region; EKS spreads control plane across AZs for availability. |
| **NLB (Network Load Balancer)** | Layer-4 AWS load balancer. EKS uses an NLB for the managed Kubernetes API endpoint; LBC uses NLBs for `Service type: LoadBalancer`. |
| **ALB (Application Load Balancer)** | Layer-7 (HTTP/HTTPS) AWS load balancer. LBC creates ALBs for Kubernetes Ingress/Gateway resources. |
| **VPC (Virtual Private Cloud)** | Your private network in AWS, containing subnets and routing; EKS worker nodes and pod IPs live in your VPC. |
| **Subnet** | Slice of a VPC CIDR in one AZ, from which ENIs get IP addresses. |
| **CIDR** | IP block notation (e.g., `10.0.0.0/19`). Used for VPC/subnet sizing. |
| **RFC1918** | Private IPv4 ranges (`10/8`, `172.16/12`, `192.168/16`) commonly used in VPCs. |
| **RFC6598 (`100.64.0.0/10`)** | Shared address space; AWS mentions it as a good secondary CIDR choice for some custom networking setups. |
| **ENI (Elastic Network Interface)** | A virtual NIC on an EC2 instance; VPC CNI attaches and manages multiple ENIs and assigns pod IPs from them. |
| **Primary ENI / Secondary ENI** | The first ENI attached at instance launch vs additional ENIs attached later for more pod IP capacity. |
| **Secondary IP mode** | Default VPC CNI mode where each pod gets one secondary IPv4 address from an ENI. |
| **Prefix delegation / Prefix mode** | VPC feature + VPC CNI mode where ENIs are assigned address prefixes (IPv4 `/28`, IPv6 `/80` per AWS docs) to increase pod IP capacity. |
| **Warm pool** | VPC CNI behavior of pre-allocating spare ENIs/IPs/prefixes to reduce pod startup latency. |
| **`ipamd`** | Node-local “IP address management daemon” used by VPC CNI to allocate IPs/prefixes and attach ENIs. |
| **`aws-node` DaemonSet** | Kubernetes DaemonSet that runs VPC CNI components on every node. |
| **`WARM_ENI_TARGET`** | VPC CNI env var controlling the number of attached-but-unused ENIs to keep ready. |
| **`WARM_IP_TARGET`** | VPC CNI env var controlling the number of unused IPs to keep ready on attached ENIs. |
| **`MINIMUM_IP_TARGET`** | VPC CNI env var ensuring a minimum number of allocated IPs; used to “front-load” capacity. |
| **`WARM_PREFIX_TARGET`** | VPC CNI env var controlling the number of spare prefixes to keep allocated in prefix mode. |
| **Cooldown cache** | VPC CNI’s 30-second hold time before reusing a freed pod IP to avoid breaking connections while kube-proxy updates rules. |
| **Managed add-on** | EKS-managed installation/upgrade of cluster add-ons (like VPC CNI), with drift-prevention for EKS-managed fields. |
| **IAM (Identity and Access Management)** | AWS permissions system; used for EKS user auth and for pods/controllers to call AWS APIs. |
| **IRSA (IAM Roles for Service Accounts)** | Pattern where Kubernetes service accounts map to IAM roles; used to grant pods AWS permissions without node instance profile access. |
| **OIDC issuer URL** | OpenID Connect endpoint used for IRSA identity federation. |
| **Admission webhook** | Kubernetes extension point that validates or mutates objects before they are persisted; can block cluster operations if misconfigured. |
| **Pod Disruption Budget (PDB)** | Kubernetes policy limiting voluntary disruptions; Auto Mode respects PDBs during node replacement/upgrades. |
| **NodePool / NodeClass** | Auto Mode abstractions for selecting instance classes, configuration, and disruption controls. |
| **AWS Load Balancer Controller (LBC)** | Kubernetes controller that provisions/updates ALBs/NLBs based on Kubernetes Ingress/Service/Gateway resources. |
| **Ingress** | Kubernetes resource describing HTTP routing to Services; LBC maps it to an ALB. |
| **Service (type `LoadBalancer`)** | Kubernetes resource exposing a Service externally; LBC maps it to an NLB by default. |
| **`spec.loadBalancerClass`** | Kubernetes Service field selecting which controller provisions a load balancer; LBC mutates it to `service.k8s.aws/nlb` by default in newer versions. |
| **Classic Load Balancer (CLB)** | Legacy AWS load balancer type provisioned by the legacy AWS cloud provider integration in Kubernetes (AWS recommends avoiding for new setups). |
| **DNS re-resolution** | Practice of refreshing DNS lookups to avoid stale IPs when EKS endpoint backends change. |
| **Backoff and jitter** | Retry technique to reduce thundering herd when many clients retry at once. |
| **`etcd_mvcc_db_total_size_in_use_in_bytes`** | etcd metric AWS highlights as the quota-enforcing “actual database usage” that can make the cluster read-only if exceeded. |
| **EKS Auto Mode** | EKS mode where AWS manages more of the data plane and core capabilities (networking, load balancing, DNS, storage, autoscaling). |
| **Managed node group** | EKS feature where AWS manages a fleet of EC2 worker nodes (patching/upgrades/scaling workflows) while you retain more control than Auto Mode. |
| **Self-managed nodes** | EC2 worker nodes you fully manage (AMI, upgrades, scaling). |
| **Fargate** | AWS serverless compute for containers; in EKS context, pods run without user-managed nodes. |
| **Karpenter** | Kubernetes autoscaler/provisioner that launches right-sized EC2 instances based on pod scheduling needs. |
| **EKS Hybrid Nodes** | EKS feature where on-prem/edge machines can join an EKS cluster as nodes. |
| **Nitro Sandboxes** | EKS feature enabling per-pod isolation inside hardware-backed micro-VMs on the AWS Nitro System. |
| **VPC endpoints (AWS PrivateLink)** | Private connectivity to AWS APIs/services from private subnets without public internet/NAT. |

## TL;DR (5 bullets max)

- **📄 EKS manages the control plane for you** (multi-AZ API servers + etcd) and exposes a stable Kubernetes API endpoint; you choose how much of the data plane you want AWS to manage (standard vs **Auto Mode**).  
- **📄 Networking is “pods get VPC IPs” by default** via the **VPC CNI**, which improves VPC-level visibility but makes **IP planning** a first-class scaling constraint.  
- **📄 Pod density is often gated by ENI/IP limits** in secondary-IP mode; AWS provides a max-pods formula and recommends tuning warm pools carefully to avoid IP waste or EC2 API throttling.  
- **📄 Prefix delegation (prefix mode) is the main knob to raise pod density** on Linux nodes, but it introduces new operational constraints (contiguous `/28` availability, fragmentation risk, max-pods configuration).  
- **📄 For ingress, install AWS Load Balancer Controller**: it watches Kubernetes objects and provisions **ALB (Ingress/Gateway)** and **NLB (Service type LoadBalancer)**, enabling a clean “ALB → pod IP” request path.

## 1. Prerequisites — concepts you need first

- **Kubernetes desired-state control loops**
  - **🧠 Engineering knowledge:** Kubernetes is built around “desired state” objects (Deployments/Services/Ingress) and controllers that continually reconcile reality to match what you declared.

- **VPC/Subnet/ENI mental model**
  - **🧠:** In AWS, EC2 network identity is expressed via ENIs in subnets. If pods get VPC IPs, each pod is effectively consuming subnet IP inventory.

- **L4 vs L7 load balancing**
  - **🧠:** NLB is typically L4 (TCP/UDP), ALB is L7 (HTTP routing). In Kubernetes, you commonly use ALB for HTTP ingress and NLB for generic TCP.

- **CNI plugin**
  - **🧠:** Kubernetes uses a Container Network Interface plugin to attach pod network interfaces. In EKS, the default is the AWS VPC CNI.

- **IAM + IRSA**
  - **🧠:** Many Kubernetes controllers need AWS API calls (create load balancers, attach ENIs). In AWS, you should attach AWS permissions to controllers using IRSA rather than giving broad node instance-profile permissions.

## 2. The problem

**What problem does EKS solve?**

- **📄 From the source:** Running Kubernetes yourself means operating a complex, stateful control plane (API servers + etcd + controllers) with strict availability/durability requirements. EKS removes that burden by running the Kubernetes control plane for you and replacing/patching it as needed.
- **📄 From the source:** Once you have a managed control plane, you still need to solve day-2 operations: node lifecycle, networking, load balancing, upgrades, and cost/security tradeoffs. EKS offers multiple data-plane models (managed node groups, Auto Mode, Fargate, etc.) to trade operational burden for control.
- **📄 From the source (networking reality):** Giving pods VPC IPs increases visibility and integration with AWS networking tools, but forces you to plan for **IP exhaustion** and instance-level ENI/IP limits as a fundamental scaling constraint.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph AWSManaged["AWS-managed (EKS control plane VPC)"]
    APINLB["NLB, EKS API endpoint"]
    APIServer["kube-apiserver (multi-AZ)"]
    Scheduler["kube-scheduler"]
    CtrlMgr["kube-controller-manager"]
    ETCD["etcd (3 AZs)"]
  end

  subgraph CustomerVPC["Customer VPC (your subnets)"]
    XENI["Requester-managed ENIs (control plane ↔ VPC)"]
    Node["Worker node (EC2)"]
    Kubelet["kubelet"]
    CNI["VPC CNI, aws-node + ipamd"]
    Pod["Pod, VPC IP"]
  end

  Dev["kubectl/CI"] --> APINLB --> APIServer
  APIServer <--> ETCD
  APIServer --> Scheduler
  APIServer --> CtrlMgr
  APIServer <--> XENI <--> Node
  Node --> Kubelet --> CNI --> Pod
```

**One-paragraph intuition:** With EKS, AWS runs the Kubernetes control plane as a resilient multi-AZ service and connects it into your VPC via requester-managed ENIs. Your workloads run on nodes (managed by you, by EKS Auto Mode, or “node-less” via Fargate). Networking is typically implemented by the VPC CNI, which allocates pod IPs from your subnets by attaching ENIs and pre-allocating warm pools of IPs/prefixes. Traffic ingress is typically handled by AWS Load Balancer Controller, which translates Kubernetes objects into ALBs/NLBs that route to your pods.

## 4. How it works — step by step

### Running example: one HTTP request, ALB → pod

We’ll trace an internet request to a service running in EKS, fronted by an **ALB** created by **AWS Load Balancer Controller** from a Kubernetes `Ingress`.

**💭 Assumption / hypothetical:** The app is `checkout`, served by a `Service` and `Deployment`, and exposed via an `Ingress` with an ALB listener rule for `checkout.example.com`.

### Step-by-step flow (what actually happens)

1. **Engineer declares intent**: apply Kubernetes YAML for Deployment/Service/Ingress to the cluster (via `kubectl`).
2. **kube-apiserver persists intent**: object specs land in etcd (control plane state).
3. **Controllers reconcile**:
   - Deployment controller ensures the desired number of pods exist.
   - Scheduler places pods onto nodes.
4. **kubelet + VPC CNI attach networking**:
   - kubelet asks VPC CNI for an IP, VPC CNI (`ipamd`) allocates a pod IP from a warm pool or calls EC2 to get more IPs/prefixes. (**📄** VPC CNI doc)
5. **AWS Load Balancer Controller reconciles `Ingress`**:
   - LBC watches the API server, sees the `Ingress`, creates/updates an **ALB** plus target groups/listeners and config based on annotations. (**📄** LBC doc)
6. **Client sends request**: user hits `https://checkout.example.com`.
7. **ALB routes to target**:
   - ALB matches host/path rule, selects a target (often pod IPs when using IP targets) in a target group, forwards HTTP to that target.
8. **Pod handles request**: request arrives at the pod IP, container responds; ALB returns the response to the client.

```mermaid
sequenceDiagram
  autonumber
  participant U as User browser
  participant ALB as ALB (created by LBC)
  participant TG as TargetGroup
  participant N as EKS worker node
  participant P as Pod (VPC IP)
  participant K8s as kube-apiserver
  participant LBC as AWS Load Balancer Controller

  U->>ALB: HTTPS request, host checkout.example.com
  ALB->>TG: Choose healthy target
  TG->>P: Forward HTTP to pod IP
  P-->>TG: HTTP response
  TG-->>ALB: Response
  ALB-->>U: Response

  Note over K8s,LBC: Control plane reconciliation happens earlier
  LBC->>K8s: Watch Ingress and Service objects
  K8s-->>LBC: Ingress spec and annotations
  LBC-->>LBC: Create and update ALB resources in AWS
```

## 5. Deep dive — internals

### 5.1 EKS control plane: what AWS runs, how it stays available

**📄 From the source:** EKS runs the Kubernetes control plane in an AWS-managed VPC, spreads it across AZs, and replaces unhealthy components automatically.

**What’s in the EKS-managed control plane (mapped to Kubernetes concepts):**
- **kube-apiserver**: your “cluster API endpoint” ultimately fans into multiple API servers.
- **etcd**: durable store for all Kubernetes objects.
- **scheduler + controller manager**: AWS describes API server nodes running these components.

**🧠 Engineering knowledge:** The most important thing to internalize is the control plane’s role is *coordination*, not data plane throughput. It decides and persists *what should run where*, and it provides APIs to observe/modify that. Your user traffic (HTTP requests to pods) does **not** flow through the control plane.

**📄 From the source:** The Kubernetes API endpoint is fronted by an **NLB**; EKS also provisions requester-managed ENIs in your VPC for control plane ↔ node communication and kubelet API features.

#### Monitoring and “read-only cluster” failure mode

**📄 From the source:** Monitor `/metrics` and key metrics for API server and etcd. A critical etcd metric is `etcd_mvcc_db_total_size_in_use_in_bytes`: if it exceeds quota, etcd stops accepting writes and the cluster becomes effectively read-only for changes like creating pods or scaling deployments.

**🧠 What this looks like in production:**
- Symptoms: deploys hang, pods can’t be created, HPA/VPA and controllers fail to update objects, but existing pods might keep serving traffic.
- Recovery often involves: deleting unused objects, compaction/defrag (where appropriate), and scaling down object churn (e.g., webhook failures causing retries).

### 5.2 Cluster endpoint connectivity: why “kubectl times out sometimes”

**📄 From the source:** EKS may replace API server instances during scaling/patching; the endpoint FQDN can resolve to new IPs; DNS TTL is 60 seconds in AWS-managed zones; clients can cache stale IPs.

**Practical guidance for Staff/Principal-level systems:**
- **🧠 Put retries in any automation that talks to Kubernetes** (CI/CD, deploy tools, controllers you write).
- **🧠 Implement DNS re-resolution** if your HTTP/TCP client caches IPs longer than TTL.
- **🧠 Always set timeouts** (many clients default to “no timeout,” which turns transient failures into stuck pipelines).

### 5.3 Data plane options: what you’re really choosing

**📄 From the source:** EKS supports multiple node types, and you can mix them.

Here’s the *engineering interpretation* of each option:

- **Managed node groups**
  - **📄:** AWS helps manage groups of EC2 instances (updates, scaling workflows); you can still customize some kubelet args (and thus influence CPU/memory policies).
  - **🧠:** Good default when you want “mostly managed” but still need node-level access, custom AMIs, or custom CNIs.

- **Self-managed nodes**
  - **📄:** You own AMIs, patching, scaling, lifecycle.
  - **🧠:** Choose if you need total control or nonstandard OS/kernel/config, but accept operational burden.

- **Auto Mode**
  - **📄:** AWS manages more of the data plane and “core components”; nodes are appliance-like, no SSH/SSM, immutable OS posture, 21-day max lifetime, integrated autoscaling and load balancing.
  - **🧠:** Choose if you want to buy down ops complexity and accept constraints (less customization, fewer “escape hatches”).

- **Fargate**
  - **📄 (from EKS architecture page):** serverless compute for pods, no instance management.
  - **🧠:** Great for spiky workloads or teams that don’t want nodes, but watch for limitations around DaemonSets, privileged workloads, and cost per resource unit.

- **Karpenter**
  - **📄:** autoscaler/provisioner launching right-sized compute on demand.
  - **🧠:** Often used with managed node groups or self-managed to improve binpacking and reduce waste; its effectiveness depends on scheduling constraints and disruption policies.

### 5.4 VPC and subnet requirements: where IP planning becomes a “hard limit”

**📄 From the source:** EKS requires a VPC and at least two subnets in different AZs; it creates 2–4 ENIs in your subnets; each cluster subnet should have at least 6 IPs free (AWS recommends 16).

**🧠 Engineering knowledge:** In AWS, each subnet has a finite inventory of IPv4 addresses. AWS reserves 5 addresses per subnet (first four and last). This means subnet sizing is not “just for nodes,” it’s for:
- worker nodes (their ENIs consume IPs),
- pods (when using VPC CNI),
- load balancers and other in-VPC resources,
- and EKS-created requester-managed ENIs for control plane integration and upgrades.

**📄 From the source:** AWS explicitly warns to avoid overlapping CIDRs between the cluster service CIDR and connected VPCs, because Service IPs can “win” and routing becomes unpredictable.

### 5.5 VPC CNI internals: ENIs, warm pools, and the max-pods formula

**📄 From the source:** VPC CNI runs as the `aws-node` DaemonSet (CNI binary + `ipamd`). `ipamd` allocates pod IPs by managing ENIs and maintaining a warm pool.

#### 5.5.1 Secondary IP mode (default): how a pod gets an IP

When kubelet creates a pod:
1. kubelet invokes the CNI binary.
2. CNI asks `ipamd` for an available IP.
3. `ipamd` returns an IP from the warm pool, or calls EC2 to attach an ENI / allocate more IPs.
4. CNI wires host ↔ pod networking.

**📄 From the source:** On delete, a pod IP goes into a 30-second cooldown cache before returning to the pool.

#### 5.5.2 Warm pool knobs and the hidden cost: unused IPs

**📄 From the source:** You tune the warm pool with:
- `WARM_ENI_TARGET` (keep N attached-but-unused ENIs)
- `WARM_IP_TARGET` (keep N unused IPs available)
- `MINIMUM_IP_TARGET` (ensure at least N allocated IPs)

**🧠 Tradeoff:** Warm pools reduce pod startup time but “reserve” subnet IPs (unused but allocated). In IP-constrained VPCs, aggressive warm pools can cause cluster-wide IP exhaustion.

#### 5.5.3 The max-pods formula in secondary IP mode (worked)

**📄 From the source:** AWS provides:

\[
maxPods = (ENIs \times (IPsPerENI - 1)) + 2
\]

Where:
- \(ENIs\) is the max ENIs for the instance type
- \(IPsPerENI\) is the max IPv4 addresses per ENI for the instance type
- the “\(-1\)” accounts for the primary IP on each ENI
- the “\(+2\)” accounts for host-networking pods like `kube-proxy` and VPC CNI

**Worked example (from AWS’s own `c5.large` numbers):**
- `c5.large`: \(ENIs=3\), \(IPsPerENI=10\)

\[
maxPods = (3 \times (10-1)) + 2 = (3 \times 9) + 2 = 29
\]

**Interpretation:** In default mode, you should not assume you can run hundreds of pods on a small instance, even if CPU/memory would allow it. You will hit **network interface and IP slot** limits first.

### 5.6 Prefix delegation (prefix mode): higher pod density, different failure modes

**📄 From the source:** With prefix mode on Linux, VPC CNI can allocate `/28` prefixes (16 IPv4 addresses) to ENIs (`ENABLE_PREFIX_DELEGATION=true`) and allocate pod IPs from those prefixes.

#### 5.6.1 Capacity accounting (worked)

**📄 From the source:** Each prefix counts as one “IP” against the IP-per-ENI limit. Example: `c5.large` has 10 IPv4 addresses per ENI; each ENI has a primary IP; if there are no secondary IPs, you can assign up to 9 prefixes to that ENI.

**💭 Assumption / hypothetical (illustrative math):**
- If an ENI has 9 prefixes and each prefix is `/28` = 16 IPs, that’s \(9 \times 16 = 144\) pod IPs potentially addressable behind that ENI.
- If the instance supports 3 ENIs, that’s up to \(3 \times 144 = 432\) pod IPs on the node *from a pure addressing perspective*.

**Important caveats:**
- **📄 From the source:** kubelet `max-pods` defaults are set for secondary IP mode; you may need to override to realize prefix mode density.
- **🧠:** CPU/memory, kube-proxy scaling, conntrack limits, and daemonset overhead often become the bottleneck long before “432 pods.”

#### 5.6.2 Warm pool in prefix mode

**📄 From the source:** Prefix mode adds `WARM_PREFIX_TARGET`. Also:
- `WARM_IP_TARGET` and `MINIMUM_IP_TARGET` override `WARM_PREFIX_TARGET` when set.

**🧠 Practical tuning mental model:**
- `WARM_PREFIX_TARGET=1` means you might keep an entire spare `/28` (up to 16 IPs) ready, which speeds bursts but can waste IPs.
- If conserving IPs matters, you can set `WARM_IP_TARGET` below 16 so you don’t keep a full extra prefix.

#### 5.6.3 Prefix mode’s unique failure: subnet fragmentation

**📄 From the source:** Prefix allocation needs contiguous `/28` blocks. Fragmented subnets can cause failures like `InsufficientCidrBlocks`. AWS suggests subnet CIDR reservations or using new/dedicated subnets for prefix mode.

### 5.7 EKS Auto Mode and networking: what changes

**📄 From the source:** Auto Mode includes pod/service networking, load balancing, DNS, storage, and autoscaling as built-in capabilities (not “you install/manage add-ons”).

**🧠 What does not change conceptually:**
- Kubernetes reconciliation model still applies.
- You still need VPC/subnet planning (Auto Mode can optimize, but it can’t create IP space out of thin air).

**🧠 What changes operationally:**
- Fewer mutable knobs (no SSH/SSM, immutable nodes).
- You configure through Kubernetes objects like NodePools/NodeClasses and disruption budgets, not by hand-editing nodes.

### 5.8 AWS Load Balancer Controller: Kubernetes objects → AWS LBs

**📄 From the source:** LBC watches:
- `Ingress` → ALB
- `Service type: LoadBalancer` → NLB
- `Gateway` API → ALB (newer LBC)

**📄 From the source:** Behavior is configured by annotations, and newer versions mutate Services to set `spec.loadBalancerClass` to select NLB provisioning.

**🧠 Engineering knowledge (what happens internally):**
- The controller runs a reconciliation loop:
  1. watch API server for objects,
  2. compute desired AWS resources,
  3. call AWS APIs to create/modify ELB resources,
  4. write status back into Kubernetes objects (e.g., ALB DNS name in status).
- This is why **IRSA** and IAM permissions are critical: without AWS API permissions, Kubernetes objects can exist, but no ALB/NLB appears.

## 6. Scaling & performance math

### 6.1 Subnet sizing sanity check (IPv4)

**📄 From the source:** AWS notes `eksctl` creates `/19` subnets by default and says that supports “more than 8000 addresses.”

**🧠 Engineering knowledge:** A `/19` has \(2^{(32-19)} = 8192\) IPv4 addresses. AWS reserves 5 per subnet, leaving **8187 usable**.

**Why this still disappears quickly with VPC CNI:**
- Each pod consumes one VPC IP (secondary IP mode) or one IP from a prefix (prefix mode).
- Each node consumes:
  - at least one ENI primary IP,
  - plus warm pool IPs/prefixes,
  - plus additional ENIs/prefixes as pods scale.
- EKS itself consumes 2–4 requester-managed ENIs in cluster subnets (**📄** network reqs), and upgrades can create new ENIs before deleting old ones (**📄** IP optimization doc).

### 6.2 Node-level max-pods (secondary IP mode) as a hard cap

From the VPC CNI doc example:
- `c5.large` max pods is **29** by formula.

**Staff-level implication:** If you run many small microservices with low CPU/memory per pod, you can hit the **networking ceiling** long before compute. Your levers become:
- use larger instances (more ENIs / IPs per ENI),
- use prefix mode (more IP capacity per ENI),
- use IPv6,
- or use custom networking / secondary CIDRs to expand address space.

### 6.3 Warm pool IP waste (illustrative)

**💭 Assumption / hypothetical:** Suppose nodes have:
- 1 warm ENI (`WARM_ENI_TARGET=1`),
- each ENI supports 10 IPs including 1 primary, so 9 usable secondary IPs.

Then “keeping one warm ENI” can reserve ~9 pod IPs per node that aren’t running pods yet. At 1,000 nodes, that’s ~9,000 IPs reserved just for warm capacity. This is why AWS warns warm pool tuning is a temporary lever and VPC design is the long-term fix. (**📄** IP optimization doc)

### 6.4 Prefix mode: why it often improves both performance and cost

**📄 From the source:** Allocating a new prefix on an existing ENI is typically faster than attaching a new ENI (AWS mentions “under a second” vs “up to 10 seconds” for ENI attach), and can reduce EC2 API calls and startup latency.

**🧠 Engineering knowledge:** Prefix mode can improve cost efficiency by increasing pod density per node (better binpacking), but only if your workloads allow consolidation (anti-affinity, PDBs, strict AZ constraints, etc. can block consolidation).

## 7. Design decisions & alternatives

### 7.1 EKS standard vs Auto Mode vs Fargate

| Option | What you manage | What AWS manages | When it’s a strong choice |
|---|---|---|---|
| **EKS standard + managed node groups** | Node groups with some customization; add-ons like CNI/LBC; rollout strategy | Control plane; parts of node lifecycle tooling | Default for many teams needing flexibility + AWS help |
| **EKS Auto Mode** | Workloads + Kubernetes-level configuration (NodePools/NodeClasses/PDBs) | Control plane + much of data plane and core capabilities | Teams prioritizing operational simplicity and hardened nodes |
| **EKS + Fargate** | Kubernetes objects; less node tuning | Control plane + serverless execution environment | Workloads that fit Fargate constraints and value “no nodes” |

### 7.2 Pod networking strategies: IPv4 secondary IP vs prefix mode vs IPv6

| Strategy | Pros | Cons / gotchas |
|---|---|---|
| **Secondary IP mode (default)** | Simple mental model, widely used, predictable | Hard pod density cap; more EC2 API calls at scale; IP exhaustion risk |
| **Prefix mode (IPv4)** | Higher density, faster scale-up, fewer ENI attaches (**📄**) | Needs contiguous `/28` blocks; subnet fragmentation; requires node replacement to migrate cleanly |
| **IPv6 clusters** | Vast address space; avoids RFC1918 exhaustion (**📄**) | You must choose ipFamily at cluster creation; hybrid nodes cannot be used with IPv6 clusters (**📄**) |

### 7.3 Ingress exposure: LBC vs legacy cloud provider

**📄 From the source:** Without LBC, Kubernetes legacy AWS cloud provider may provision Classic Load Balancers; AWS recommends installing AWS Load Balancer Controller.

**🧠 Engineering view:** Controllers that own AWS resources are part of your control plane “surface area.” You should treat their IAM, rollouts, and failure modes as production-critical.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| etcd hits quota and becomes read-only | `etcd_mvcc_db_total_size_in_use_in_bytes` alarm (**📄**) | New pods/deploy updates fail; existing traffic may continue | Reduce object churn, delete unused objects, compaction/defrag procedures | Capacity planning, limit noisy controllers/webhooks, monitor metrics |
| `kubectl`/clients time out during control plane patching | Client logs, increased API errors (**📄**) | CI/CD flakes, automation stalls | Retry with backoff + jitter; re-resolve DNS; set timeouts (**📄**) | Standardize resilient client libraries and timeouts |
| Subnet IP exhaustion | VPC/subnet free IP metrics, failed pod scheduling, CNI errors | Pods cannot start, nodes cannot scale | Add subnets/CIDRs; move nodes; enable IPv6 / custom networking | Size VPC/subnets for growth (**📄**), monitor IP inventory |
| ENI/IP-per-ENI limit reached on a node | CNI errors, pending pods despite CPU/mem | Pod placement fails on that node | Scale out (more nodes) or change instance type | Use correct `max-pods`, consider prefix mode/IPv6 |
| Prefix mode allocation fails due to fragmentation | VPC CNI logs show `InsufficientCidrBlocks` (**📄**) | Pods can’t get IPs, scale-out stalls | Move to new subnet, use subnet reservations | Dedicated subnets or reservations for prefixes (**📄**) |
| Admission webhook blocks critical operations | API server latency, rejected requests (**📄**) | Cluster instability, deployment failures | Fix webhook, fail-open policy, shorter timeout | Avoid catch-all rules; use safe policies (**📄**) |
| LBC can’t provision ALB/NLB due to IAM | Controller logs; Ingress/Service status stuck | App not reachable externally | Fix IRSA/IAM permissions; re-reconcile | Least-privilege IAM, deployment validation gates |

## 9. Critical evaluation

- **Strengths**
  - **📄** Multi-AZ control plane with automated replacement reduces operational toil and improves baseline reliability.
  - **📄** VPC-native pod IPs integrate well with AWS networking visibility and security primitives.
  - **📄** Auto Mode offers a path to operational simplicity with hardened nodes and managed capabilities.

- **Weaknesses / hidden assumptions**
  - **🧠 IPs are a scarce resource in IPv4**. “Pods get VPC IPs” means every team’s scaling plan is also an IP plan.
  - **🧠 Control plane is shared responsibility at the edges**: even though AWS runs it, your admission webhooks/controllers can still overload it.
  - **🧠 Prefix mode solves density but adds new failure modes** (fragmentation) that require proactive subnet design and migration planning.

- **Improvements you can propose as a Staff/Principal**
  - **🧠 Standardize a cluster networking capacity model**: subnet sizing targets, per-node max-pods baselines, and alerting on IP runway.
  - **🧠 Treat controllers as “production services”**: SLOs for LBC/CNI, upgrade runbooks, canary rollouts, and IAM drift detection.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- **Problem statement:** “We want Kubernetes, but we don’t want to run etcd and API servers ourselves; we also need predictable production operations.”
- **Decision:** “Use EKS to outsource control plane ops; choose data plane model based on constraints: managed node groups vs Auto Mode vs Fargate.”
- **Networking deep dive:** “In EKS, pods get VPC IPs via VPC CNI; that makes IP planning and ENI limits the dominant scaling constraint.”
- **Ingress story:** “Use AWS Load Balancer Controller to map Kubernetes Ingress/Services to ALB/NLB; the request path is ALB → pod IP.”
- **Operational story:** “Monitor control plane metrics; plan for endpoint IP churn; implement retries/timeouts; plan VPC/subnet growth; choose prefix mode/IPv6 when density demands it.”

### Follow-up questions with model answers

- **Q: What’s the most common hidden scaling limit in EKS networking?**  
  **A:** IPv4 address consumption. In default VPC CNI mode, each pod consumes a VPC IP, and per-node pod count is capped by ENI and IP-per-ENI limits, not just CPU/memory.

- **Q: Why would prefix delegation increase pod density?**  
  **A:** Instead of allocating individual secondary IPs (limited per ENI), VPC CNI can allocate `/28` prefixes to an ENI, greatly increasing the number of pod IPs available per ENI, while keeping ENI count limits the same.

- **Q: What failure mode can make an EKS cluster “read-only”?**  
  **A:** etcd exceeding its quota. AWS highlights `etcd_mvcc_db_total_size_in_use_in_bytes`; when it exceeds quota, etcd stops accepting writes and mutating API calls fail.

- **Q: Why do clients sometimes see timeouts during EKS control plane maintenance?**  
  **A:** API server backends can be replaced and endpoint IPs change; with DNS caching and TTL behavior, clients may temporarily use stale IPs. Implement DNS re-resolution, retries, and timeouts.

### Common mistakes

- Treating subnet sizing as a one-time setup, then hitting IP exhaustion in production.
- Turning on prefix mode without planning for subnet fragmentation and migration (node replacement).
- Running “catch-all” admission webhooks with fail-closed and long timeouts.
- Installing LBC/CNI/controllers without a robust IRSA/IAM model (or giving overly broad node IAM permissions).

## 11. Key insights & reusable patterns

- **Managed control plane ≠ managed operations**: you still need disciplined controller/webhook design and monitoring.
- **Networking is capacity planning**: pod IP assignment makes IPs and ENIs a core scaling dimension.
- **Prefer “design fixes” over “tuning fixes”**: IPv6 and VPC CIDR planning beat warm pool micromanagement long-term.
- **Controllers are the bridge between Kubernetes and cloud APIs**: treat them like production services with IAM, rollout, and SLOs.

## 12. Common misconceptions

- “Kubernetes scaling is mostly CPU/memory.”  
  **🧠:** In EKS with VPC CNI, scaling is often gated first by **IP/ENI capacity**.

- “The control plane is AWS’s problem, so my cluster can’t go read-only.”  
  **📄 + 🧠:** etcd quotas and API server load can still manifest as availability issues; AWS tells you what to monitor and what can happen.

- “Prefix mode is a free win.”  
  **📄:** It improves density, but contiguous `/28` availability and fragmentation become real operational concerns.

## 13. Revision cheat sheet

- **EKS control plane HA**: at least 2 API servers + 3 etcd across 3 AZs (**📄**).
- **Cluster subnets**: EKS creates 2–4 ENIs; need ≥6 IPs free per subnet, AWS recommends ≥16 (**📄**).
- **VPC CNI default**: secondary IP mode, warm pools, 30s cooldown cache (**📄**).
- **Max pods formula (secondary IP mode)**: \((ENIs \times (IPsPerENI - 1)) + 2\) (**📄**).
- **Prefix mode**: allocate `/28` prefixes to ENIs, each prefix counts as one IP against the ENI limit (**📄**).
- **Ingress**: AWS Load Balancer Controller maps `Ingress` → ALB, `Service LoadBalancer` → NLB (**📄**).

## 14. Self-test questions

Q1: In EKS, what is the control plane responsible for vs the data plane?
<details><summary>Answer</summary>
The control plane stores cluster state (etcd), serves the Kubernetes API (kube-apiserver), and runs scheduling/control loops (scheduler/controllers). The data plane is where workloads run: nodes, kubelet, kube-proxy, and pods. User application traffic generally flows to pods via Services/load balancers, not through the control plane.
</details>

Q2: Why can a cluster have “spare” IPs allocated but still feel IP-constrained?
<details><summary>Answer</summary>
Because VPC CNI maintains warm pools of IPs/ENIs/prefixes for faster pod startup. Those IPs are allocated from subnets even if no pods are currently using them, reducing subnet free-IP runway.
</details>

Q3: What two different mechanisms can cap pods per node in EKS networking?
<details><summary>Answer</summary>
First, EC2 instance limits: max ENIs per instance and max IPs per ENI. Second, kubelet configuration such as `max-pods`, which may be set conservatively (especially when migrating to prefix mode).
</details>

Q4: What’s a prefix mode-specific failure mode you must design for?
<details><summary>Answer</summary>
Subnet fragmentation leading to inability to allocate contiguous `/28` blocks, causing prefix allocation failures like `InsufficientCidrBlocks`. Mitigations include new/dedicated subnets or subnet CIDR reservations.
</details>

## References

- AWS Documentation: [What is Amazon EKS?](https://docs.aws.amazon.com/eks/latest/userguide/what-is-eks.html)  
- AWS Documentation: [Amazon EKS architecture](https://docs.aws.amazon.com/eks/latest/userguide/eks-architecture.html)  
- AWS Documentation: [EKS Control Plane (Best Practices)](https://docs.aws.amazon.com/eks/latest/best-practices/control-plane.html)  
- AWS Documentation: [Manage compute resources by using nodes](https://docs.aws.amazon.com/eks/latest/userguide/eks-compute.html)  
- AWS Documentation: [Automate cluster infrastructure with EKS Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/automode.html)  
- AWS Documentation: [Amazon EKS Best Practices Guide — Introduction](https://docs.aws.amazon.com/eks/latest/best-practices/introduction.html)  
- AWS Documentation: [Amazon VPC CNI (Best Practices)](https://docs.aws.amazon.com/eks/latest/best-practices/vpc-cni.html)  
- AWS Documentation: [Optimizing IP Address Utilization (Best Practices)](https://docs.aws.amazon.com/eks/latest/best-practices/ip-opt.html)  
- AWS Documentation: [Prefix Mode for Linux (Best Practices)](https://docs.aws.amazon.com/eks/latest/best-practices/prefix-mode-linux.html)  
- AWS Documentation: [View Amazon EKS networking requirements for VPC and subnets](https://docs.aws.amazon.com/eks/latest/userguide/network-reqs.html)  
- AWS Documentation: [Route internet traffic with AWS Load Balancer Controller](https://docs.aws.amazon.com/eks/latest/userguide/aws-load-balancer-controller.html)  

