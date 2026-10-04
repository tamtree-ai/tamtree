# Choose a setup

Pick how to run Tamtree. Most people start on one server and move to Kubernetes only when they need to.

```mermaid
flowchart TD
    K{"Already run a<br/>Kubernetes cluster?"} -- "yes" --> KP["Running on Kubernetes"]
    K -- "no" --> M{"Need more than one machine,<br/>or no single point of failure?"}
    M -- "yes" --> IP["Infrastructure as code<br/>aws-eks or gcp-gke"]
    M -- "no" --> F{"Spending as little as<br/>possible on a first try?"}
    F -- "yes" --> AP["Hosting it for almost nothing"]
    F -- "no" --> B{"Want the server built<br/>for you on Hetzner<br/>or DigitalOcean?"}
    B -- "yes" --> CP["Cloud providers"]
    B -- "no" --> OP["Running on one server"]
```

- [Running on one server](one-server.md): One machine with Docker Compose and real HTTPS.
- [Hosting it for almost nothing](almost-free.md): Two low-cost ways to put a first instance online.
- [Running on Kubernetes](kubernetes.md): Deploy with the Helm chart.
- [Cloud providers](cloud-providers.md): Ready-made setups for Hetzner and DigitalOcean, and a recipe for Fly.io.
- [Infrastructure as code](infrastructure-as-code.md): Build the servers and services with OpenTofu.

Not sure which size you need? [Sizing](../size-and-cost/sizing.md) gives the bands, and [What it costs](../size-and-cost/costs.md) prices each setup.
