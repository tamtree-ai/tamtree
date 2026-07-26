{{/* Name helpers */}}
{{- define "tamtree.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "tamtree.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- if contains $name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}
{{- end -}}

{{- define "tamtree.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/* Labels */}}
{{- define "tamtree.labels" -}}
helm.sh/chart: {{ include "tamtree.chart" . }}
{{ include "tamtree.selectorLabels" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: tamtree
{{- end -}}

{{- define "tamtree.selectorLabels" -}}
app.kubernetes.io/name: {{ include "tamtree.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "tamtree.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "tamtree.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}

{{- define "tamtree.image" -}}
{{- printf "%s:%s" .Values.image.repository (default .Chart.AppVersion .Values.image.tag) -}}
{{- end -}}

{{/* Secret holding sensitive env — an operator-supplied existing secret or the
     chart-created one (both expose the same keys, consumed via envFrom). */}}
{{- define "tamtree.secretName" -}}
{{- if .Values.secrets.existingSecret -}}
{{- .Values.secrets.existingSecret -}}
{{- else -}}
{{- printf "%s-secret" (include "tamtree.fullname" .) -}}
{{- end -}}
{{- end -}}

{{/* SEC-D2 pod-level security context. */}}
{{- define "tamtree.podSecurityContext" -}}
runAsNonRoot: true
runAsUser: 1000
runAsGroup: 1000
fsGroup: 1000
seccompProfile:
  type: RuntimeDefault
{{- with .Values.podSecurityContext }}
{{ toYaml . }}
{{- end }}
{{- end -}}

{{/* SEC-D2 container-level security context: readOnlyRootFilesystem + no
     privilege escalation + drop ALL capabilities. Writable paths are provided
     as emptyDir mounts (see tamtree.writableVolumes / VolumeMounts). */}}
{{- define "tamtree.containerSecurityContext" -}}
runAsNonRoot: true
readOnlyRootFilesystem: true
allowPrivilegeEscalation: false
capabilities:
  drop:
    - ALL
{{- with .Values.securityContext }}
{{ toYaml . }}
{{- end }}
{{- end -}}

{{/* Writable emptyDirs for a readOnlyRootFilesystem app pod: /tmp (general +
     tempfiles) and the agent filesystem sandbox scratch dir. */}}
{{- define "tamtree.writableVolumes" -}}
- name: tmp
  emptyDir: {}
- name: sandbox
  emptyDir: {}
{{- end -}}

{{- define "tamtree.writableVolumeMounts" -}}
- name: tmp
  mountPath: /tmp
- name: sandbox
  mountPath: /var/tamtree/sandbox
{{- end -}}

{{/* Derived connection strings (bundled infra service names, or BYO override). */}}
{{- define "tamtree.databaseUrl" -}}
{{- if .Values.externalDatabase.url -}}
{{- .Values.externalDatabase.url -}}
{{- else if .Values.postgresql.enabled -}}
{{- $pg := .Values.postgresql.auth -}}
{{- printf "postgresql+asyncpg://%s:%s@%s-postgresql:5432/%s" $pg.username $pg.password (include "tamtree.fullname" .) $pg.database -}}
{{- end -}}
{{- end -}}

{{/* SEC-C1 runtime connection: the non-owner tamtree_app role (api/webhook).
     Explicit override wins; else derived from the bundled Postgres. */}}
{{- define "tamtree.runtimeDatabaseUrl" -}}
{{- if .Values.externalDatabase.runtimeUrl -}}
{{- .Values.externalDatabase.runtimeUrl -}}
{{- else if .Values.postgresql.enabled -}}
{{- $pg := .Values.postgresql.auth -}}
{{- printf "postgresql+asyncpg://tamtree_app:%s@%s-postgresql:5432/%s" $pg.appPassword (include "tamtree.fullname" .) $pg.database -}}
{{- end -}}
{{- end -}}

{{/* SEC-C1 worker connection: the non-owner tamtree_engine role. */}}
{{- define "tamtree.engineDatabaseUrl" -}}
{{- if .Values.externalDatabase.engineUrl -}}
{{- .Values.externalDatabase.engineUrl -}}
{{- else if .Values.postgresql.enabled -}}
{{- $pg := .Values.postgresql.auth -}}
{{- printf "postgresql+asyncpg://tamtree_engine:%s@%s-postgresql:5432/%s" $pg.enginePassword (include "tamtree.fullname" .) $pg.database -}}
{{- end -}}
{{- end -}}

{{/* H1 (§10.3) thread-store connection: the dedicated tamtree_threads role. */}}
{{- define "tamtree.threadsDatabaseUrl" -}}
{{- if .Values.externalDatabase.threadsUrl -}}
{{- .Values.externalDatabase.threadsUrl -}}
{{- else if .Values.postgresql.enabled -}}
{{- $pg := .Values.postgresql.auth -}}
{{- printf "postgresql+asyncpg://tamtree_threads:%s@%s-postgresql:5432/%s" $pg.threadsPassword (include "tamtree.fullname" .) $pg.database -}}
{{- end -}}
{{- end -}}

{{- define "tamtree.redisUrl" -}}
{{- if .Values.externalRedis.url -}}
{{- .Values.externalRedis.url -}}
{{- else if .Values.redis.enabled -}}
{{- printf "redis://%s-redis:6379/0" (include "tamtree.fullname" .) -}}
{{- end -}}
{{- end -}}

{{- define "tamtree.temporalAddress" -}}
{{- if .Values.config.temporal.address -}}
{{- .Values.config.temporal.address -}}
{{- else if .Values.temporal.enabled -}}
{{- printf "%s-temporal:7233" (include "tamtree.fullname" .) -}}
{{- end -}}
{{- end -}}

{{- define "tamtree.objectStoreUrl" -}}
{{- $os := .Values.config.objectStore -}}
{{- if $os.prefix -}}
{{- printf "s3://%s/%s" $os.bucket $os.prefix -}}
{{- else -}}
{{- printf "s3://%s" $os.bucket -}}
{{- end -}}
{{- end -}}

{{- define "tamtree.s3EndpointUrl" -}}
{{- if .Values.config.objectStore.endpointUrl -}}
{{- .Values.config.objectStore.endpointUrl -}}
{{- else if .Values.minio.enabled -}}
{{- printf "http://%s-minio:9000" (include "tamtree.fullname" .) -}}
{{- end -}}
{{- end -}}

{{/* Pod annotations for every Tamtree Deployment (H11/H12, O2).

     `tamtree.dev/plugin-set-hash` is what makes a plugin rollout a *rolling
     update* rather than a manual restart: after CI builds an image from the
     exported requirements, `helm upgrade --set plugins.setHash=<hash>` changes
     the pod template, and Kubernetes drains and replaces each Deployment with
     its own machinery. Nothing here watches or reconciles — drain-and-replace
     is native behaviour, and O2 deliberately adds no controller (D-H8).

     Defaults to "none", so a chart that never sets it renders a stable value
     and never rolls on its own. Operator `podAnnotations` merge on top. */}}
{{- define "tamtree.podAnnotations" -}}
tamtree.dev/plugin-set-hash: {{ .Values.plugins.setHash | default "none" | quote }}
{{- with .Values.podAnnotations }}
{{ toYaml . }}
{{- end }}
{{- end -}}

{{/* Shared envFrom for every Tamtree role: non-secret ConfigMap + secret. */}}
{{- define "tamtree.envFrom" -}}
- configMapRef:
    name: {{ include "tamtree.fullname" . }}-env
- secretRef:
    name: {{ include "tamtree.secretName" . }}
{{- end -}}
