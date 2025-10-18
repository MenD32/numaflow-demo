## PREREQUISITIES

- kind cluster on docker desktop (loading images doesn't work on podman, IDK why)

```bash
unalias docker
unset KIND_EXPERIMENTAL_PROVIDER
```

## QUICKSTART NUMAFLOW INSTALL

```bash
kubectl create ns numaflow-system
kubectl apply -n numaflow-system -f https://raw.githubusercontent.com/numaproj/numaflow/main/config/install.yaml
kubectl apply -f https://raw.githubusercontent.com/numaproj/numaflow/main/examples/0-isbsvc-jetstream.yaml
# wait 40 seconds for server to start, and port-forward
sleep 40
kubectl -n numaflow-system port-forward deployment/numaflow-server 8443:8443 &
```


## BUILD SPLITTER

```bash
cd split
docker build -t localhost/splitter:latest .
# load docker image to kind
kind load docker-image localhost/splitter:latest
cd -
```

## BUILD YOLOV8

```bash
cd yolov8
docker build -t localhost/yolo:latest .
# load docker image to kind
kind load docker-image localhost/yolo:latest
cd -
```

## BUILD COMPILER

```bash
cd reduce
docker build -t localhost/compiler:latest .
# load docker image to kind
kind load docker-image localhost/compiler:latest
cd -
```

## RUN

```bash
k port-forward svc/simple-pipeline-in 12000:8443 &
curl -kq -X POST -d "https://eu-central-1.linodeobjects.com/savant-data/demo/lpr_test_1080p.mp4" https://localhost:12000/vertices/in
```
