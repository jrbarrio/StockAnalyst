import {Component, type ReactNode} from 'react';
import {Message} from './Message';

/** Shows a message instead of an empty page if drawing a part of it fails. */
export class ErrorBoundary extends Component<{children: ReactNode}, {failed: boolean}> {
  override state = {failed: false};

  static getDerivedStateFromError() {
    return {failed: true};
  }

  override render() {
    return this.state.failed ? (
      <Message kind="error">Something went wrong. Reload the page to try again.</Message>
    ) : (
      this.props.children
    );
  }
}
