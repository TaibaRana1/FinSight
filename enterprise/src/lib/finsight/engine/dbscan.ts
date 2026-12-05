/**
 * DBSCAN (Density-Based Spatial Clustering of Applications with Noise) — structured pipeline.
 * Deterministic TypeScript implementation used to cluster payment records and expose
 * noise points (= transactions that fit no density cluster) as structured anomalies.
 */

export interface DbscanInputPoint {
  id: string;
  x: number;
  y: number;
}

export interface DbscanOutput {
  labels: number[]; // cluster id per point, -1 = noise
  coreIndices: number[];
  clusterCount: number;
}

function regionQuery(points: DbscanInputPoint[], idx: number, eps: number): number[] {
  const neighbours: number[] = [];
  const p = points[idx];
  const epsSq = eps * eps;
  for (let j = 0; j < points.length; j++) {
    const q = points[j];
    const dx = p.x - q.x;
    const dy = p.y - q.y;
    if (dx * dx + dy * dy <= epsSq) neighbours.push(j);
  }
  return neighbours;
}

/**
 * Classic DBSCAN.
 * @param points normalised feature points
 * @param eps   neighbourhood radius
 * @param minPts minimum points to form a dense region
 */
export function dbscan(points: DbscanInputPoint[], eps: number, minPts: number): DbscanOutput {
  const n = points.length;
  const labels = new Array<number>(n).fill(-2); // -2 = unvisited, -1 = noise
  const coreIndices: number[] = [];
  let clusterId = 0;

  for (let i = 0; i < n; i++) {
    if (labels[i] !== -2) continue;
    const neighbours = regionQuery(points, i, eps);
    if (neighbours.length < minPts) {
      labels[i] = -1; // mark noise for now (may be claimed by a cluster later)
      continue;
    }
    // start new cluster
    labels[i] = clusterId;
    coreIndices.push(i);
    const queue = [...neighbours];
    for (let qi = 0; qi < queue.length; qi++) {
      const j = queue[qi];
      if (labels[j] === -1) labels[j] = clusterId; // noise -> border point
      if (labels[j] !== -2) continue;
      labels[j] = clusterId;
      const jNeighbours = regionQuery(points, j, eps);
      if (jNeighbours.length >= minPts) {
        coreIndices.push(j);
        queue.push(...jNeighbours.filter((k) => labels[k] === -2));
      }
    }
    clusterId++;
  }

  return { labels, coreIndices, clusterCount: clusterId };
}

/** Map raw transactions into DBSCAN feature space. */
export function buildFeatures(
  amounts: number[],
  timingRisk: number[]
): DbscanInputPoint[] {
  const min = Math.min(...amounts);
  const max = Math.max(...amounts);
  const logMin = Math.log10(Math.max(min, 1));
  const logMax = Math.log10(Math.max(max, 10));
  return amounts.map((amount, i) => ({
    id: String(i),
    x: (Math.log10(Math.max(amount, 1)) - logMin) / Math.max(logMax - logMin, 1e-9),
    y: Math.min(Math.max(timingRisk[i], 0), 1),
  }));
}
