import React, { Component, ErrorInfo, ReactNode } from 'react';

interface Props {
  children?: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Uncaught error:', error, errorInfo);
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: '20px', color: '#dc2626', backgroundColor: '#fef2f2', border: '1px solid #fca5a5', borderRadius: '8px', margin: '20px', fontFamily: 'sans-serif' }}>
          <h2 style={{ marginTop: 0 }}>Something went wrong in the application.</h2>
          <p>Please check the console for more details. Below is the error message:</p>
          <pre style={{ whiteSpace: 'pre-wrap', padding: '12px', backgroundColor: '#fafafa', border: '1px solid #e5e7eb', borderRadius: '4px', color: '#1f2937' }}>
            {this.state.error && this.state.error.toString()}
          </pre>
        </div>
      );
    }

    return (this as any).props.children;
  }
}
