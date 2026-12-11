const BLOCKED_DOMAINS = [
  'wikipedia.org', 'zhihu.com', 'baidu.com', 'baike.baidu.com', 'reddit.com', 'quora.com',
  'youtube.com', 'youtu.be', 'linkedin.com', 'facebook.com', 'instagram.com', 'twitter.com', 'x.com',
  'tiktok.com', 'pinterest.com', 'medium.com', 'substack.com', 'forbes.com', 'bloomberg.com',
  'reuters.com', 'statista.com', 'alibaba.com', '1688.com', 'made-in-china.com', 'globalsources.com',
  'amazon.com', 'amazon.de', 'amazon.co.uk', 'ebay.com', 'aliexpress.com', 'indiamart.com',
  'tradeindia.com', 'kompass.com', 'thomasnet.com', 'europages.com', 'europages.co.uk', 'dnb.com',
  'zoominfo.com', 'crunchbase.com', 'pitchbook.com', 'revenuebase.ai', 'ensun.io', 'metoree.com',
  'directindustry.com', 'globalspec.com', 'yellowpages.com', 'yelp.com', 'glassdoor.com',
  'indeed.com', 'trustpilot.com', 'g2.com', 'capterra.com', 'shopify.com', 'wordpress.com',
];

const LISTICLE_RE = /\b(top\s+\d+|best\s+\d+|\d+\s+best|\d+\s+top|directory|list of|rankings?)\b|排行榜|十大|盘点|汇总|大全/i;

export type BuyerRole = 'distributor' | 'importer' | 'manufacturer' | 'any';

const ROLE_TERMS: Record<BuyerRole, string> = {
  distributor: 'distributor wholesaler supplier',
  importer: 'importer buyer procurement',
  manufacturer: 'manufacturer factory OEM',
  any: 'company official website',
};

export function buildCompanySearchQuery(product: string, country: string, role: BuyerRole): string {
  const parts = [country.trim(), product.trim(), ROLE_TERMS[role]].filter(Boolean);
  const base = parts.join(' ');
  const exclusions = '-wikipedia -alibaba -amazon -linkedin -youtube -"top 10"';
  const combined = `${base} ${exclusions}`.trim();
  return combined.length <= 128 ? combined : base.slice(0, 128);
}

export function isLikelyCompanyDomain(domain: string, title = ''): boolean {
  const d = domain.trim().toLowerCase();
  if (!d) return false;
  if (BLOCKED_DOMAINS.some(b => d === b || d.endsWith('.' + b))) return false;
  if (LISTICLE_RE.test(title)) return false;
  return true;
}
