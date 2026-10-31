# Cloud Deployment Guide

## Overview

The Plant Disease Identification System server is designed to run in two modes:
1. **Development Mode:** Laptop-based (current)
2. **Cloud Mode:** Remote server (future)

## Architecture for Cloud Deployment

### Current (Laptop) Architecture
```
ESP32-S3-CAM → Local Wi-Fi → Laptop (FastAPI) → Local Models → Result
```

### Cloud Architecture
```
ESP32-S3-CAM → Internet → Cloud Server (FastAPI) → Cloud Models → Result
```

## Cloud Platform Options

### Option 1: Railway (Easiest)
- Simple git-based deployment
- Automatic SSL
- Built-in CI/CD
- Free tier available
- Suitable for Python/FastAPI

### Option 2: Render
- Similar to Railway
- Good documentation
- Free tier available
- Supports background workers

### Option 3: Fly.io
- Docker-based deployment
- Global edge network
- Good performance
- Reasonable free tier

### Option 4: AWS/GCP/Azure
- Full control
- More complex setup
- Pay-as-you-go
- Suitable for production at scale

## Migration Steps

### 1. Update Server Configuration

```bash
# In .env file
SERVER_HOST=0.0.0.0
SERVER_PORT=8000
DEVICE_TOKEN=your_secure_token_here

# Cloud-specific
CORS_ORIGINS=https://your-domain.com  # Update to your domain
```

### 2. Update ESP32 Firmware

```cpp
// In config.h
#define SERVER_URL "https://your-cloud-domain.com"  // Change to HTTPS
#define DEVICE_TOKEN "your_secure_token_here"
```

### 3. Enable HTTPS

The ESP32 needs to handle HTTPS certificates:

```cpp
// In wifi_manager.cpp (future implementation)
#include <WiFiClientSecure.h>

WiFiClientSecure client;
client.setCACert(root_ca_certificate);  // Add SSL certificate
```

### 4. Deploy to Cloud (Railway Example)

```bash
# Install Railway CLI
npm install -g @railway/cli

# Login
railway login

# Initialize project
railway init

# Add PostgreSQL (optional, for metadata)
railway add postgresql

# Add Redis (optional, for caching)
railway add redis

# Deploy
railway up
```

### 5. Configure Environment Variables

Set these in cloud platform dashboard:
- `DEVICE_TOKEN`
- `GEMINI_API_KEY`
- `SERVER_HOST=0.0.0.0`
- `SERVER_PORT=8000`
- `CORS_ORIGINS=https://your-domain.com`

### 6. Update ESP32 for HTTPS

The ESP32 needs the root CA certificate for your cloud domain:

```cpp
// Add to firmware
const char* root_ca = \
"-----BEGIN CERTIFICATE-----\n"
"MIIDxTCCAq2gAwIBAgIQAqxcJmoLQJuPC3nyrkYldzANBgkqhkiG9w0BAQUFADBs\n"
"... (full certificate) ...\n"
"-----END CERTIFICATE-----\n";

// Use in WiFiClientSecure
client.setCACert(root_ca);
```

## Performance Considerations

### Model Deployment

**Option A: Models on Cloud Compute**
- Deploy models with server
- Faster inference (GPU available)
- Higher cost
- Better for production

**Option B: Models on ESP32 (Future)**
- Use TensorFlow Lite for Microcontrollers
- Lower accuracy
- Offline capability
- Lower cost

**Option C: Hybrid**
- Quick inference on device
- Complex analysis on cloud
- Best of both worlds

### Scaling

For multiple devices:
- Use load balancer
- Horizontal scaling of FastAPI instances
- Queue system for analysis jobs (Celery/Redis)
- Database for metadata (PostgreSQL)

## Cost Estimates

### Railway (Free Tier)
- $5/month after free tier
- 512 MB RAM
- 1 vCPU
- 1 GB storage

### Render (Free Tier)
- Free for web services
- $7/month for worker
- 512 MB RAM
- Shared CPU

### AWS EC2 (t3.medium)
- ~$30/month
- 2 vCPU
- 4 GB RAM
- + storage costs

## Security for Cloud Deployment

1. **HTTPS Required**
   - SSL certificate (automatic on Railway/Render)
   - ESP32 must handle HTTPS

2. **Device Token**
   - Rotate tokens periodically
   - Use strong random tokens
   - Store securely in environment variables

3. **API Rate Limiting**
   - Limit requests per device
   - Prevent abuse
   - Use Redis for rate limiting

4. **Input Validation**
   - Validate all inputs
   - Sanitize file uploads
   - Prevent injection attacks

## Testing Cloud Deployment

### 1. Local Testing with Cloud Simulation
```bash
# Run server locally with cloud configuration
export SERVER_URL=http://localhost:8000
python main.py
```

### 2. Staging Deployment
- Deploy to staging environment first
- Test with one ESP32 device
- Verify all endpoints
- Check SSL certificate

### 3. Production Deployment
- Update DNS to point to cloud server
- Update ESP32 firmware with cloud URL
- Deploy all devices
- Monitor logs

## Monitoring

### Cloud Platform Monitoring
- CPU/memory usage
- Request rate
- Error rate
- Response time

### Application Monitoring
- Add logging to FastAPI
- Track inspection count
- Monitor model performance
- Alert on failures

## Rollback Plan

If cloud deployment fails:
1. Keep laptop server as backup
2. Revert ESP32 firmware to local URL
3. Switch DNS back to local (if applicable)
4. Document issues and fix

## Documentation Update Required

After cloud deployment:
1. Update server URL in documentation
2. Update ESP32 firmware config
3. Document cloud-specific settings
4. Update troubleshooting guide

## Notes

- Keep both laptop and cloud deployment options
- Use environment variables for all configuration
- Test HTTPS thoroughly before full deployment
- Have rollback plan ready
