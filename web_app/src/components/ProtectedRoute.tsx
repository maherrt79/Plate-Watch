import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { Alert, Box, CircularProgress } from '@mui/material';
import { useAuth } from '../contexts/AuthContextDefinition';
import type { RoleType } from '../services/api';

interface ProtectedRouteProps {
    children: React.ReactNode;
    roles?: RoleType[];
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ children, roles }) => {
    const { isAuthenticated, isLoading, user } = useAuth();
    const location = useLocation();

    if (isLoading) {
        return (
            <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: 240 }}>
                <CircularProgress color="primary" />
            </Box>
        );
    }

    if (!isAuthenticated) {
        return <Navigate to="/login" replace state={{ from: location }} />;
    }

    if (roles && user && !roles.includes(user.role)) {
        return (
            <Alert severity="error" sx={{ mt: 2 }}>
                Insufficient permissions: role <strong>{user.role}</strong> cannot access this view.
            </Alert>
        );
    }

    return <>{children}</>;
};
