# S3-compatible ecosystem

A curated collection of open-source projects that support custom
S3 endpoints and can be integrated with Hidden S3 and other
S3-compatible storage solutions.

Not all projects listed here have been tested with Hidden S3.
Compatibility may depend on configuration and supported S3 API features.

Hidden S3 is not affiliated with the listed projects and assumes
no responsibility for their security, reliability, or functionality.

Contributions to this list are welcome. See [CONTRIBUTING.md](./CONTRIBUTING.md).

## Table of contents

- [Backup and recovery](#backup-and-recovery)
- [File access and sharing](#file-access-and-sharing)
- [Command-line tools](#command-line-tools)
- [Databases and analytics](#databases-and-analytics)
- [Development and deployment](#development-and-deployment)
- [Machine learning](#machine-learning)
- [Monitoring and observability](#monitoring-and-observability)
- [SDKs and libraries](#sdks-and-libraries)

## Backup and recovery

- [Kopia](https://github.com/kopia/kopia) - Back up files and directories to a snapshot repository.
- [pgBackRest](https://github.com/pgbackrest/pgbackrest) - Store PostgreSQL backups and archived WAL files.
- [restic](https://github.com/restic/restic) - Create encrypted snapshots and restore individual files.
- [Velero](https://github.com/velero-io/velero) - Back up Kubernetes resources using the AWS plugin.

## File access and sharing

- [Filestash](https://github.com/mickael-kerjean/filestash) - Browse and manage objects in a web interface.
- [Nextcloud](https://github.com/nextcloud/server) - Connect a bucket as external storage in Nextcloud Files.
- [s3fs-fuse](https://github.com/s3fs-fuse/s3fs-fuse) - Mount a bucket as a local filesystem using FUSE.
- [SFTPGo](https://github.com/drakkan/sftpgo) - Give users SFTP access to files stored in a bucket.

## Command-line tools

- [AWS CLI](https://github.com/aws/aws-cli) - Manage buckets and transfer objects from shell scripts.
- [rclone](https://github.com/rclone/rclone) - Sync local directories and copy files between storage providers.
- [s5cmd](https://github.com/peak/s5cmd) - Run bulk object transfers in parallel.

## Databases and analytics

- [Apache Hadoop](https://github.com/apache/hadoop) - Read and write datasets through the S3A filesystem connector.
- [ClickHouse](https://github.com/ClickHouse/ClickHouse) - Query files in a bucket and export query results with the `s3` function.
- [DuckDB](https://github.com/duckdb/duckdb) - Query remote Parquet and CSV files with the `httpfs` extension.
- [Trino](https://github.com/trinodb/trino) - Run SQL queries over tables backed by object storage.

## Development and deployment

- [Argo Workflows](https://github.com/argoproj/argo-workflows) - Pass files between workflow steps through an artifact repository.
- [Distribution](https://github.com/distribution/distribution) - Store container image layers and manifests in a bucket.
- [Gitea](https://github.com/go-gitea/gitea) - Keep repository archives and release attachments in object storage.
- [Woodpecker CI](https://github.com/woodpecker-ci/woodpecker) - Publish build artifacts with the S3 plugin.

## Machine learning

- [DVC](https://github.com/treeverse/dvc) - Share versioned datasets and models through an S3 remote.
- [MLflow](https://github.com/mlflow/mlflow) - Keep model files and other experiment artifacts in a bucket.

## Monitoring and observability

- [Grafana Loki](https://github.com/grafana/loki) - Store log chunks and index files.
- [Grafana Mimir](https://github.com/grafana/mimir) - Retain historical metrics in object storage.
- [Grafana Tempo](https://github.com/grafana/tempo) - Store distributed traces for later analysis.
- [Thanos](https://github.com/thanos-io/thanos) - Archive Prometheus data blocks for long-term querying.

## SDKs and libraries

- [AWS SDK for Go v2](https://github.com/aws/aws-sdk-go-v2) - Connect Go applications to a custom S3 endpoint.
- [AWS SDK for Java 2.x](https://github.com/aws/aws-sdk-java-v2) - Build Java applications that read and write objects.
- [Boto3](https://github.com/boto/boto3) - Automate bucket and object operations in Python.
- [s3fs](https://github.com/fsspec/s3fs) - Open S3 objects as file-like objects in Python.
