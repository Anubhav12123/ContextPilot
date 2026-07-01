/**
 * Thin HTTP client for the ContextPilot FastAPI backend. Every method maps
 * 1:1 to a REST endpoint in `contextpilot/api/routers/`.
 */

export interface SearchResult {
  chunk_id: string;
  file_path: string;
  content: string;
  start_line: number;
  end_line: number;
  language: string;
  score: number;
  retriever: string;
  symbol_name: string | null;
}

export interface AskAnswer {
  answer: string;
  sources: SearchResult[];
  query: string;
}

export interface Convention {
  category: string;
  language: string;
  rule: string;
  examples: string[];
  confidence: number;
  sample_size: number;
}

export interface ConventionViolation {
  convention: Convention;
  line: number | null;
  excerpt: string;
  suggestion: string;
}

export interface IndexStats {
  file_count: number;
  chunk_count: number;
  symbol_count: number;
  convention_count: number;
  commit_count: number;
  bug_pattern_count: number;
  last_indexed_at: number | null;
  index_health: string;
}

export interface GitCommit {
  commit_hash: string;
  message: string;
  author: string;
  timestamp: number;
  summary: string | null;
}

export interface ArchitectureEntry {
  file_or_module: string;
  source: string;
  text: string;
}

export interface ArchitectureResponse {
  documentation: ArchitectureEntry[];
  commits: GitCommit[];
}

export interface SymbolContextResponse {
  symbol: {
    name: string;
    kind: string;
    file_path: string;
    start_line: number;
    end_line: number;
    signature: string | null;
    docstring: string | null;
  };
  implementation: SearchResult | null;
  call_sites: SearchResult[];
  change_history: GitCommit[];
}

export class ContextPilotClient {
  constructor(
    private baseUrl: string,
    private repoPath: string,
  ) {}

  setRepoPath(repoPath: string): void {
    this.repoPath = repoPath;
  }

  private async post<T>(path: string, body: Record<string, unknown>): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ repo: this.repoPath, ...body }),
    });
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(`ContextPilot API ${path} failed (${response.status}): ${detail}`);
    }
    return response.json() as Promise<T>;
  }

  private async get<T>(path: string, params: Record<string, string> = {}): Promise<T> {
    const query = new URLSearchParams({ repo: this.repoPath, ...params }).toString();
    const response = await fetch(`${this.baseUrl}${path}?${query}`);
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(`ContextPilot API ${path} failed (${response.status}): ${detail}`);
    }
    return response.json() as Promise<T>;
  }

  async health(): Promise<boolean> {
    try {
      const response = await fetch(`${this.baseUrl}/health`);
      return response.ok;
    } catch {
      return false;
    }
  }

  indexStatus(): Promise<IndexStats> {
    return this.get<IndexStats>("/index/status");
  }

  triggerIndex(): Promise<IndexStats> {
    return this.post<IndexStats>("/index", {});
  }

  search(query: string, k = 5): Promise<SearchResult[]> {
    return this.post<SearchResult[]>("/search", { query, k });
  }

  findSimilar(snippet: string, k = 5): Promise<SearchResult[]> {
    return this.post<SearchResult[]>("/similar", { snippet, k });
  }

  ask(question: string): Promise<AskAnswer> {
    return this.post<AskAnswer>("/ask", { question });
  }

  listConventions(language?: string): Promise<Convention[]> {
    return this.get<Convention[]>("/conventions", language ? { language } : {});
  }

  checkConventions(code: string, language: string): Promise<ConventionViolation[]> {
    return this.post<ConventionViolation[]>("/conventions/check", { code, language });
  }

  architecture(fileOrModule: string): Promise<ArchitectureResponse> {
    return this.get<ArchitectureResponse>(`/architecture/${encodeURIComponent(fileOrModule)}`);
  }

  symbolContext(name: string): Promise<SymbolContextResponse[]> {
    return this.get<SymbolContextResponse[]>(`/symbols/${encodeURIComponent(name)}`);
  }
}
