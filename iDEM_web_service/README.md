
# **iDEM_web_service — Production Deployment (Docker Swarm)**

This repository contains the orchestration layer (`iDEM_web_service`) for a multi-service iDEM system composed of:

* **Text Classifier** (Complexity / Typology)
* **Text Simplifier** (LLM-based)
* **Text Translator** (future module)
* **iDEM_web_service API Gateway** (Flask + Gunicorn)
* **PostgreSQL Database**

All services run as **containers** and are orchestrated using **Docker Swarm** for production-grade deployments.
The architecture supports **horizontal scaling**, **secret management**, and **independent microservice updates**.

---

> **Note:** The NLP services (`text-classifier`, `text-simplifier`, `text-translator`) live in separate repositories and must be built as Docker images before deploying the stack.

---

#  **Architecture Overview**

Each microservice is deployed as a separate container and communicates internally over the Swarm overlay network.

```
 ┌───────────────────────┐        ┌─────────────────────────┐
 │      iDEM API (8000)  │◀──────▶│  PostgreSQL (5432)      │
 └──────────┬────────────┘        └─────────────────────────┘
            │
            │ HTTP (internal)
            ▼
 ┌─────────────────────────────┬─────────────────────────────┐
 │ classifier-service (5000)   │ simplifier-service (5001)   │
 └─────────────────────────────┴─────────────────────────────┘
```

Optional:

```
       translator-service (5002)
```

---
> **Before deploying, you *must* clone and build the classifier & simplifier repositories.**
> Instructions are below.

---

# **Step 0 — Clone & Build Required Services (IMPORTANT)**

### Clone repos:

```bash
git clone https://github.com/Nouran-Khallaf/text-classifier
git clone https://github.com/bottsn/text-simplifier.git
git clone https://github.com/bottsn/iDEM_web_service.git

```

#  **Build Required Docker Images**
From each microservice repository:
### Text Classifier

```bash
cd ../text-classifier
docker build -t text-classifier:latest -f service/Dockerfile .
```

### Text Simplifier

```bash
cd ../text-simplifier
docker build -t text-simplifier:latest -f service/Dockerfile .
```

### iDEM_web_service

```bash
cd ../iDEM_web_service
docker build -t idem_web_service-api:latest -f app/Dockerfile .
```
---


# **Production Deployment (Swarm)**

## 1- Initialize (only once per machine)

```bash
docker swarm init
```

## 2-Secret Management (Hugging Face Token)**

The **simplifier-service** requires a Hugging Face access token.

Docker Swarm provides secure secret storage.

### Create the secret once:

```bash
printf "hf_XXXXXXXXXXXXXXXXXXXXXXXX" | docker secret create hugging_face_token -
```

Check:

```bash
docker secret ls
```
## 3- Deploy the stack

From the `iDEM_web_service` directory:

```bash
cd iDEM_web_service
docker stack deploy -c docker-compose.yml idem_web_service
```

### Verify

```bash
docker stack services idem_web_service
docker stack ps idem_web_service
```

---

# **Testing the Deployment**

### Health check

```bash
curl http://localhost:8000/api/health
```

### Full processing pipeline

```bash
curl -X POST http://localhost:8000/api/process_sentences \
  -H "Content-Type: application/json" \
  -d '{
    "text": "While recent advances in artificial intelligence have enabled more efficient data processing, many organisations still struggle to integrate these technologies into existing workflows in a way that is transparent, ethical, and aligned with user needs.",
    "target_lang": "en"
  }'
```

---

# **Stopping the Stack**

```bash
docker stack rm idem_web_service
```

---

# **Updating Services (rolling updates)**

After building a new image, simply redeploy:

```bash
docker stack deploy -c docker-compose.yml idem_web_service
```

---


# **Logs & Debugging**

### View API logs

```bash
docker service logs -f idem_web_service_api
```

### View Simplifier logs

```bash
docker service logs -f idem_web_service_simplifier-service
```

---

# **Local (Non-Swarm) Development**

For local development without Swarm:

```bash
docker compose up --build
```


---


