# Deploying NestWorth on Existing AWS EC2 Ubuntu Instance

## 1. Pull Latest Code & Build Frontend
```bash
cd ~/us-realestate-price-prediction
git pull origin main
npm --prefix frontend run build
```

## 2. Configure Nginx Reverse Proxy
```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/nestworth
sudo ln -sf /etc/nginx/sites-available/nestworth /etc/nginx/sites-enabled/nestworth
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl restart nginx
```

## 3. Configure systemd Auto-Start Services
```bash
sudo cp deploy/nestworth-backend.service /etc/systemd/system/
sudo cp deploy/nestworth-frontend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now nestworth-backend nestworth-frontend
```

## 4. Verify
```bash
curl http://localhost/api/v1/health
sudo systemctl status nestworth-backend nestworth-frontend nginx
```
