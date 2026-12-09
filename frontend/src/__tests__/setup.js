import "@testing-library/jest-dom";

// Polyfill ResizeObserver for Recharts components inside jsdom
class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver = ResizeObserverMock;
