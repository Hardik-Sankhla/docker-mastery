import { Pool } from 'pg';
import Redis from 'ioredis';
import { Queue, Worker } from 'bullmq';

const pgPool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: 10,
});

const redis = new Redis(process.env.REDIS_URL || 'redis://redis:6379', {
  maxRetriesPerRequest: 3,
});

// Job queue
const emailQueue = new Queue('emails', { connection: redis });

// Worker to process emails
const emailWorker = new Worker('emails', async (job) => {
  const { to, subject, body } = job.data;
  console.log(`Processing email to ${to}: ${subject}`);
  
  // Simulate email sending
  await new Promise(resolve => setTimeout(resolve, 1000));
  
  // Store in database
  await pgPool.query(
    'INSERT INTO emails (to_email, subject, body, sent_at) VALUES ($1, $2, $3, NOW())',
    [to, subject, body]
  );
  
  console.log(`Email sent to ${to}`);
}, { connection: redis });

// Periodic job - cleanup old emails
const cleanupQueue = new Queue('cleanup', { connection: redis });
const cleanupWorker = new Worker('cleanup', async () => {
  console.log('Running cleanup job...');
  const result = await pgPool.query(
    'DELETE FROM emails WHERE sent_at < NOW() - INTERVAL \'30 days\''
  );
  console.log(`Cleaned up ${result.rowCount} old emails`);
}, { connection: redis });

// Schedule cleanup daily
setInterval(async () => {
  await cleanupQueue.add('daily-cleanup', {});
}, 24 * 60 * 60 * 1000);

// Health check endpoint (if needed)
const express = require('express');
const app = express();
app.get('/health', async (_req, res) => {
  try {
    await pgPool.query('SELECT 1');
    await redis.ping();
    res.json({ status: 'healthy', timestamp: new Date().toISOString() });
  } catch (error) {
    res.status(503).json({ status: 'unhealthy', error: error.message });
  }
});

const PORT = process.env.WORKER_PORT || 3001;
app.listen(PORT, () => {
  console.log(`Worker health server on port ${PORT}`);
});

// Graceful shutdown
process.on('SIGTERM', async () => {
  console.log('SIGTERM received, shutting down workers...');
  await emailWorker.close();
  await cleanupWorker.close();
  await pgPool.end();
  await redis.quit();
  process.exit(0);
});

console.log('Workers started...');