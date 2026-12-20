import "./config/env.js";
import os from "node:os";
import express from "express";
import { pathToFileURL } from "node:url";
import connectDB from "./config/db.js";
import { serve } from "inngest/express";
import { inngest, functions } from "./inngest/index.js";
import { stripeWebhooks } from "./controllers/stripeWebhooks.js";

/**
 * Dedicated Third-Party & Background Worker Service
 * Isolates Stripe webhooks, Inngest workflows (Clerk sync, seat expiry,
 * pending booking recovery cron, Brevo SMTP emails, show reminders)
 * from the stateless core Web API container.
 */
const workerApp = express();

// Stripe webhook requires the raw request body for signature verification.
workerApp.post("/api/stripe", express.raw({ type: "application/json" }), stripeWebhooks);

workerApp.use(express.json({ limit: "2mb" }));

workerApp.get("/health", (req, res) => {
  res.json({
    status: "ok",
    role: "worker",
    hostname: os.hostname(),
    inngestFunctions: functions.length,
    uptimeSeconds: Math.round(process.uptime()),
  });
});

workerApp.use("/api/inngest", serve({ client: inngest, functions }));

export async function startWorker() {
  await connectDB();
  const port = Number(process.env.WORKER_PORT || 3001);
  const server = workerApp.listen(port, "0.0.0.0", () => {
    console.log(`Third-party worker listening on port ${port} (${functions.length} Inngest functions)`);
  });

  const shutdown = (signal) => {
    console.log(`Worker received ${signal}, shutting down gracefully...`);
    server.close(() => process.exit(0));
  };
  process.on("SIGTERM", () => shutdown("SIGTERM"));
  process.on("SIGINT", () => shutdown("SIGINT"));
  return server;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  startWorker().catch((error) => {
    console.error("Worker startup failed:", error.message);
    process.exitCode = 1;
  });
}

export default workerApp;
