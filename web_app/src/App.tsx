import { Suspense, lazy, useEffect } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import {
  Container,
  Typography,
  AppBar,
  Toolbar,
  Box,
  Button,
  Chip,
  ThemeProvider,
  CssBaseline,
  CircularProgress,
} from '@mui/material';
import { BrowserRouter, Routes, Route, Link } from 'react-router-dom';
import { SightingsList } from './components/SightingsList';
import LocalPoliceIcon from '@mui/icons-material/LocalPolice';
import theme from './theme';
import { ToastProvider } from './contexts/ToastContext';
import { useToast } from './contexts/ToastContextDefinition';
import { AuthProvider } from './contexts/AuthContext';
import { useAuth } from './contexts/AuthContextDefinition';
import { ProtectedRoute } from './components/ProtectedRoute';
import { setupInterceptors } from './services/api';
import { ErrorBoundary } from './components/ErrorBoundary';

const LoginPage = lazy(() => import('./pages/LoginPage'));
const AlertsPage = lazy(() => import('./pages/AlertsPage'));
const MapDashboard = lazy(() => import('./pages/MapDashboard'));
const AnalyticsDashboard = lazy(() => import('./pages/AnalyticsDashboard'));
const DevicesPage = lazy(() => import('./pages/DevicesPage'));
const HotlistManager = lazy(() =>
  import('./components/HotlistManager').then((m) => ({ default: m.HotlistManager }))
);

const queryClient = new QueryClient();

function Dashboard() {
  return (
    <>
      <Typography variant="h4" gutterBottom color="primary">
        Recent Sightings
      </Typography>
      <SightingsList />
    </>
  );
}

function PageLoader() {
  return (
    <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: 240 }}>
      <CircularProgress color="primary" />
    </Box>
  );
}

function AppContent() {
  const { showToast } = useToast();
  const { user, isAuthenticated, logout } = useAuth();

  useEffect(() => {
    return setupInterceptors(showToast);
  }, [showToast]);

  return (
    <Box sx={{ flexGrow: 1, minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <AppBar position="static" elevation={0}>
        <Container maxWidth="xl">
          <Toolbar disableGutters>
            <LocalPoliceIcon sx={{ mr: 2, color: 'primary.main' }} />
            <Typography variant="h6" component="div" sx={{ flexGrow: 1, textTransform: 'uppercase', letterSpacing: 1 }}>
              Plate-Watch <Box component="span" sx={{ color: 'primary.main' }}>PRO</Box>
            </Typography>
            {isAuthenticated && (
              <>
                <Button color="inherit" component={Link} to="/">Dashboard</Button>
                <Button color="inherit" component={Link} to="/alerts" sx={{ color: 'primary.main', fontWeight: 'bold' }}>Live Feed</Button>
                <Button color="inherit" component={Link} to="/map">Map</Button>
                <Button color="inherit" component={Link} to="/hotlists">Hotlists</Button>
                <Button color="inherit" component={Link} to="/devices">Devices</Button>
                <Button color="inherit" component={Link} to="/analytics">Analytics</Button>
                {user && (
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, ml: 2 }}>
                    <Chip
                      label={`${user.username} (${user.role})`}
                      size="small"
                      color={user.role === 'admin' ? 'primary' : 'default'}
                      variant="outlined"
                    />
                    <Button color="inherit" size="small" onClick={logout}>
                      Logout
                    </Button>
                  </Box>
                )}
              </>
            )}
          </Toolbar>
        </Container>
      </AppBar>
      <Container maxWidth="xl" sx={{ mt: 4, flex: 1 }}>
        <ErrorBoundary>
          <Suspense fallback={<PageLoader />}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
              <Route path="/alerts" element={<ProtectedRoute><AlertsPage /></ProtectedRoute>} />
              <Route path="/map" element={<ProtectedRoute><MapDashboard /></ProtectedRoute>} />
              <Route path="/hotlists" element={<ProtectedRoute><HotlistManager /></ProtectedRoute>} />
              <Route path="/devices" element={<ProtectedRoute><DevicesPage /></ProtectedRoute>} />
              <Route path="/analytics" element={<ProtectedRoute><AnalyticsDashboard /></ProtectedRoute>} />
            </Routes>
          </Suspense>
        </ErrorBoundary>
      </Container>
    </Box>
  );
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <ToastProvider>
          <BrowserRouter>
            <AuthProvider>
              <AppContent />
            </AuthProvider>
          </BrowserRouter>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
