import React, { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
    Alert,
    Box,
    Button,
    Paper,
    TextField,
    Typography,
} from '@mui/material';
import LocalPoliceIcon from '@mui/icons-material/LocalPolice';
import { useAuth } from '../contexts/AuthContextDefinition';
import { formatApiError } from '../utils/errorFormat';

interface RedirectState {
    from?: { pathname?: string };
}

const LoginPage: React.FC = () => {
    const { login } = useAuth();
    const navigate = useNavigate();
    const location = useLocation();
    const fromPath = ((location.state as RedirectState | null)?.from?.pathname) || '/';

    const [username, setUsername] = useState('admin');
    const [password, setPassword] = useState('');
    const [error, setError] = useState<string | null>(null);
    const [submitting, setSubmitting] = useState(false);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError(null);
        setSubmitting(true);
        try {
            await login(username.trim(), password);
            navigate(fromPath, { replace: true });
        } catch (err) {
            setError(formatApiError(err));
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '75vh' }}>
            <Paper sx={{ p: 4, width: '100%', maxWidth: 420 }}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, mb: 2 }}>
                    <LocalPoliceIcon color="primary" fontSize="large" />
                    <Box>
                        <Typography variant="h5" sx={{ letterSpacing: 1, textTransform: 'uppercase' }}>
                            Plate-Watch <Box component="span" sx={{ color: 'primary.main' }}>PRO</Box>
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                            Command Center Operator Sign-In
                        </Typography>
                    </Box>
                </Box>

                {error && (
                    <Alert severity="error" sx={{ mb: 2 }}>
                        {error}
                    </Alert>
                )}

                <form onSubmit={handleSubmit}>
                    <TextField
                        label="Username"
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        fullWidth
                        required
                        autoFocus
                        margin="normal"
                        size="small"
                    />
                    <TextField
                        label="Password"
                        type="password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        fullWidth
                        required
                        margin="normal"
                        size="small"
                    />
                    <Button
                        type="submit"
                        variant="contained"
                        color="primary"
                        fullWidth
                        disabled={submitting || !username.trim() || !password}
                        sx={{ mt: 2 }}
                    >
                        {submitting ? 'Signing In...' : 'Sign In'}
                    </Button>
                </form>

                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>
                    Local dev bootstrap credentials: <code>admin</code> / <code>admin123</code> (configurable via{' '}
                    <code>BOOTSTRAP_ADMIN_*</code>).
                </Typography>
            </Paper>
        </Box>
    );
};

export default LoginPage;
