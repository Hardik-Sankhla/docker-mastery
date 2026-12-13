import express, { Request, Response, NextFunction } from 'express';
import helmet from 'helmet';
import compression from 'compression';
import { Pool } from 'pg';
import Redis from 'ioredis';

const app = express();
const PORT = process.env.PORT || 3000;

// Database connection
const pgPool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: 20,
  idleTimeoutMillis: 30000,
  connectionTimeoutMillis: 2000,
});

// Redis connection
const redis = new Redis(process.env.REDIS_URL || 'redis://redis:6379', {
  maxRetriesPerRequest: 3,
  retryStrategy: (times) => Math.min(times * 50, 2000),
});

// Security middleware
app.use(helmet());
app.use(compression());
app.use(express.json());

// Health check endpoint
app.get('/health', async (_req: Request, res: Response) => {
  try {
    await pgPool.query('SELECT 1');
    await redis.ping();
    res.json({ 
      status: 'healthy', 
      timestamp: new Date().toISOString(),
      database: 'connected',
      cache: 'connected'
    });
  } catch (error) {
    res.status(503).json({ 
      status: 'unhealthy', 
      timestamp: new Date().toISOString(),
      error: error instanceof Error ? error.message : 'Unknown error'
    });
  }
});

// Ready endpoint
app.get('/ready', (_req: Request, res: Response) => {
  res.json({ status: 'ready', timestamp: new Date().toISOString() });
});

// Example API endpoints
app.get('/api/hello', (_req: Request, res: Response) => {
  res.json({ 
    message: 'Hello from microservices API! 🐳',
    nodeVersion: process.version,
    environment: process.env.NODE_ENV
  });
});

app.get('/api/users', async (_req: Request, res: Response) => {
  try {
    const result = await pgPool.query('SELECT * FROM users LIMIT 10');
    res.json({ users: result.rows });
  } catch (error) {
    res.status(500).json({ error: 'Database query failed' });
  }
});

// Cache example
app.post('/api/cache', async (req: Request, res: Response) => {
  const { key, value, ttl = 300 } = req.body;
  if (!key || !value) {
    return res.status(400).json({ error: 'key and value required' });
  }
  await redis.setex(key, ttl, JSON.stringify(value));
  res.json({ success: true });
});

app.get('/api/cache/:key', async (req: Request, res: Response) => {
  const value = await redis.get(req.params.key);
  if (!value) {
    return res.status(404).json({ error: 'Not found' });
  }
  res.json({ value: JSON.parse(value) });
});

// Error handling
app.use((_req: Request, res: Response, _next: NextFunction) => {
  res.status(404).json({ error: 'Not found' });
});

app.use((err: Error, _req: Request, res: Response, _next: NextFunction) => {
  console.error(err);
  res.status(500).json({ error: 'Internal server error' });
});

// Graceful shutdown
process.on('SIGTERM', async () => {
  console.log('SIGTERM received, shutting down gracefully...');
  await pgPool.end();
  await redis.quit();
  process.exit(0);
});

// Start server
app.listen(PORT, () => {
  console.log(`API server running on port ${PORT} in ${process.env.NODE_ENV} mode`);
});

export default app;