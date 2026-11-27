import { defineRailway, github, project, service, volume } from "railway/iac";

export default defineRailway(() => {
  const uzVisionAiVolume = volume("uz-vision-ai-volume", {
    alerts: { usage: { "100": {}, "80": {}, "95": {} } },
    allowOnlineResize: true,
    region: "iad",
    sizeMB: 500,
  });

  const uzvisionMcp = service("uzvision-mcp", {
    build: { buildEnvironment: "V3", builder: "DOCKERFILE", dockerfilePath: "Dockerfile.mcp" },
    replicas: { iad: 1 },
  });

  const uzVisionAi = service("uz-vision-ai", {
    build: { buildEnvironment: "V3", builder: "DOCKERFILE", dockerfilePath: "Dockerfile.app" },
    replicas: { iad: 1 },
    volumeMounts: { "/app/backend/data": uzVisionAiVolume },
  });

  const uzvisionMcp2 = service("uzvision-mcp2", {
    source: github("zhhdzhhd6-boop/uzvision-mcp"),
    build: { buildEnvironment: "V3", builder: "DOCKERFILE", dockerfilePath: "Dockerfile" },
    deploy: {
      startCommand: "python -m mcp_server.server",
      healthcheckPath: "/health",
      healthcheckTimeout: 30,
      restartPolicyType: "ON_FAILURE",
      restartPolicyMaxRetries: 3,
    },
    replicas: { iad: 1 },
  });

  return project("uz-vision-ai", {
    variables: { managed: false },
    resources: [uzvisionMcp, uzVisionAi, uzvisionMcp2, uzVisionAiVolume],
  });
});