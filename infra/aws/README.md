# AWS deployment

This Terraform configuration deploys the Pure Nutrition Flask app on one Ubuntu 24.04 EC2 instance in `us-east-1`.

## Architecture

- One `t3.micro` EC2 instance with an encrypted 8 GB `gp3` root disk.
- Nginx serves the app through HTTPS and proxies it to Gunicorn on localhost.
- A dedicated IAM role reads API keys from Systems Manager Parameter Store. Keys are not stored in Git or Terraform state.
- Recipe generation tries Gemini's free Flash model chain, then an optional OpenRouter `:free` model chain. If those providers are unavailable, a local recipe builder still returns a recipe from the listed ingredients. No paid model is selected.
- SSH is not opened to the internet.
- A small VPC and public subnet are created for this app. No NAT Gateway or load balancer is created.

The app source is cloned from the public `main` branch of `Suzisuza/pure-nutrition` during first boot.

## Before Terraform

In Systems Manager Parameter Store, create this required parameter in `us-east-1`:

- Name: `/pure-nutrition/gemini-api-key`
- Tier: Standard
- Type: SecureString
- KMS key: `alias/aws/ssm`
  - Value: the Gemini API key

Enter the key only in AWS. Never add it to a project file, Terraform variable, command history, or GitHub. `/pure-nutrition/openrouter-api-key` is optional and used only as a second AI provider; if neither AI provider responds, the app uses its local recipe builder.

## Deploy

From Ubuntu, in this directory:

```bash
terraform init
terraform plan
terraform apply
```

Review the plan before applying. When Terraform finishes, get the public URL with:

```bash
terraform output website_url
```

The first boot installs the app and can take several minutes. The site uses HTTPS on its public IP; a custom domain is not configured.

## Costs and cleanup

This small, continuously running instance uses Free Tier credits while the account remains eligible. The on-demand list-price estimate is about USD 11.88/month for the instance, public IPv4 address, and 8 GB disk, before data transfer or taxes. Free Tier credits and eligibility can change; check the AWS Billing console before deployment and regularly while the server is running. Do not upgrade the account if the requirement is zero out-of-pocket cost.

After the project review, destroy the Terraform-managed AWS resources with `terraform destroy`. Separately delete the manually created Parameter Store key when the hosted app is no longer needed.

TLS is configured during first boot with a short-lived Let's Encrypt certificate for the instance's public IP. HTTP redirects to HTTPS. Certbot's renewal timer renews the certificate and a deploy hook reloads Nginx. The public IP can change if Terraform replaces the instance, so use the current Terraform output for `website_url`.
