{{- define "freight-voice-agents.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "freight-voice-agents.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "freight-voice-agents.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "freight-voice-agents.labels" -}}
app.kubernetes.io/name: {{ include "freight-voice-agents.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{- define "freight-voice-agents.selectorLabels" -}}
app.kubernetes.io/name: {{ include "freight-voice-agents.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}
