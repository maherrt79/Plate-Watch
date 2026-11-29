import React from 'react';
import { Box, Button, Paper, Typography } from '@mui/material';
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline';

interface ErrorBoundaryProps {
    children: React.ReactNode;
}

interface ErrorBoundaryState {
    hasError: boolean;
    errorMessage: string;
}

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
    constructor(props: ErrorBoundaryProps) {
        super(props);
        this.state = { hasError: false, errorMessage: '' };
    }

    static getDerivedStateFromError(error: Error): ErrorBoundaryState {
        return {
            hasError: true,
            errorMessage: error?.message || 'An unexpected rendering error occurred.',
        };
    }

    handleReset = () => {
        this.setState({ hasError: false, errorMessage: '' });
    };

    render() {
        if (this.state.hasError) {
            return (
                <Paper sx={{ p: 4, textAlign: 'center', maxWidth: 560, mx: 'auto', mt: 6 }}>
                    <ErrorOutlineIcon color="error" sx={{ fontSize: 48, mb: 1 }} />
                    <Typography variant="h5" color="error" gutterBottom>
                        Something went wrong
                    </Typography>
                    <Typography variant="body2" color="textSecondary" sx={{ mb: 3 }}>
                        {this.state.errorMessage}
                    </Typography>
                    <Box sx={{ display: 'flex', gap: 2, justifyContent: 'center' }}>
                        <Button variant="outlined" color="primary" onClick={this.handleReset}>
                            Try Again
                        </Button>
                        <Button variant="contained" color="primary" onClick={() => window.location.reload()}>
                            Reload Page
                        </Button>
                    </Box>
                </Paper>
            );
        }

        return this.props.children;
    }
}
