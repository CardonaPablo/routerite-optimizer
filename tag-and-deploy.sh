docker build -t routerite-optimizer:latest .
docker tag routerite-optimizer:latest us-central1-docker.pkg.dev/routerite-460619/optimizer-deploys/routerite-optimizer:latest
docker push us-central1-docker.pkg.dev/routerite-460619/optimizer-deploys/routerite-optimizer