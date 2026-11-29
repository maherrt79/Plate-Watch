import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
    Alert,
    Box,
    Button,
    Chip,
    Dialog,
    DialogActions,
    DialogContent,
    DialogContentText,
    DialogTitle,
    Grid,
    IconButton,
    Paper,
    Switch,
    Table,
    TableBody,
    TableCell,
    TableContainer,
    TableHead,
    TableRow,
    TextField,
    Typography,
} from '@mui/material';
import ContentCopyIcon from '@mui/icons-material/ContentCopy';
import DeleteIcon from '@mui/icons-material/Delete';
import DevicesIcon from '@mui/icons-material/Devices';
import { format } from 'date-fns';
import {
    createDevice,
    deleteDevice,
    getDevices,
    updateDevice,
    type Device,
} from '../services/api';
import { useToast } from '../contexts/ToastContextDefinition';
import { useAuth } from '../contexts/AuthContextDefinition';

const DevicesPage: React.FC = () => {
    const queryClient = useQueryClient();
    const { showToast } = useToast();
    const { user } = useAuth();
    const isAdmin = user?.role === 'admin';
    const [locationId, setLocationId] = useState('');
    const [provisionedKey, setProvisionedKey] = useState<{ locationId: string; apiKey: string } | null>(null);
    const [pendingDelete, setPendingDelete] = useState<Device | null>(null);

    const { data: devices = [] } = useQuery({
        queryKey: ['devices'],
        queryFn: getDevices,
    });

    const createMutation = useMutation({
        mutationFn: createDevice,
        onSuccess: (created) => {
            queryClient.invalidateQueries({ queryKey: ['devices'] });
            setLocationId('');
            setProvisionedKey({ locationId: created.location_id, apiKey: created.api_key });
            showToast(`Device ${created.location_id} registered`, 'success');
        },
    });

    const updateMutation = useMutation({
        mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
            updateDevice(id, { is_active }),
        onSuccess: (updated) => {
            queryClient.invalidateQueries({ queryKey: ['devices'] });
            showToast(
                `${updated.location_id} ${updated.is_active ? 'activated' : 'deactivated'}`,
                'info'
            );
        },
    });

    const deleteMutation = useMutation({
        mutationFn: deleteDevice,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['devices'] });
            setPendingDelete(null);
            showToast('Device removed', 'success');
        },
    });

    const handleRegister = (e: React.FormEvent) => {
        e.preventDefault();
        const trimmed = locationId.trim();
        if (trimmed) {
            createMutation.mutate({ location_id: trimmed, is_active: true });
        }
    };

    const handleCopyKey = async () => {
        if (!provisionedKey) return;
        try {
            await navigator.clipboard.writeText(provisionedKey.apiKey);
            showToast('API key copied to clipboard', 'success');
        } catch {
            showToast('Could not copy automatically — please copy manually', 'warning');
        }
    };

    return (
        <Box sx={{ width: '100%' }}>
            <Typography variant="h5" gutterBottom sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                <DevicesIcon color="primary" /> Edge Device Management
            </Typography>

            {provisionedKey && (
                <Alert
                    severity="warning"
                    sx={{ mb: 3 }}
                    onClose={() => setProvisionedKey(null)}
                    action={
                        <Button
                            color="inherit"
                            size="small"
                            startIcon={<ContentCopyIcon />}
                            onClick={handleCopyKey}
                        >
                            Copy Key
                        </Button>
                    }
                >
                    Save this API key for <strong>{provisionedKey.locationId}</strong> now — it will not be shown again:{' '}
                    <code>{provisionedKey.apiKey}</code>
                </Alert>
            )}

            {isAdmin ? (
                <Paper sx={{ p: 2, mb: 4 }}>
                    <form onSubmit={handleRegister}>
                        <Grid container spacing={2} alignItems="center">
                            <Grid size={{ xs: 12, sm: 9 }}>
                                <TextField
                                    label="Location ID"
                                    placeholder="e.g. JABLEH_NORTH_01"
                                    value={locationId}
                                    onChange={(e) => setLocationId(e.target.value)}
                                    fullWidth
                                    required
                                    size="small"
                                />
                            </Grid>
                            <Grid size={{ xs: 12, sm: 3 }}>
                                <Button
                                    type="submit"
                                    variant="contained"
                                    color="primary"
                                    fullWidth
                                    disabled={createMutation.isPending || !locationId.trim()}
                                >
                                    Register Device
                                </Button>
                            </Grid>
                        </Grid>
                    </form>
                </Paper>
            ) : (
                <Alert severity="info" sx={{ mb: 3 }}>
                    Read-only view: <strong>admin</strong> role is required to register, toggle, or remove edge devices.
                </Alert>
            )}

            <TableContainer component={Paper}>
                <Table>
                    <TableHead>
                        <TableRow>
                            <TableCell>Location ID</TableCell>
                            <TableCell>Key ID</TableCell>
                            <TableCell>Status</TableCell>
                            <TableCell>Last Heartbeat</TableCell>
                            <TableCell align="right">Actions</TableCell>
                        </TableRow>
                    </TableHead>
                    <TableBody>
                        {devices.map((device) => (
                            <TableRow key={device.id}>
                                <TableCell sx={{ fontWeight: 'bold' }}>{device.location_id}</TableCell>
                                <TableCell>
                                    <code>{device.api_key_id}</code>
                                </TableCell>
                                <TableCell>
                                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                                        <Switch
                                            checked={device.is_active}
                                            disabled={!isAdmin || updateMutation.isPending}
                                            onChange={(e) =>
                                                updateMutation.mutate({
                                                    id: device.id,
                                                    is_active: e.target.checked,
                                                })
                                            }
                                            size="small"
                                        />
                                        <Chip
                                            label={device.is_active ? 'Active' : 'Inactive'}
                                            color={device.is_active ? 'success' : 'default'}
                                            size="small"
                                            variant="outlined"
                                        />
                                    </Box>
                                </TableCell>
                                <TableCell>
                                    {device.last_seen ? format(new Date(device.last_seen), 'PPpp') : 'Never'}
                                </TableCell>
                                <TableCell align="right">
                                    {isAdmin && (
                                        <IconButton
                                            color="error"
                                            size="small"
                                            onClick={() => setPendingDelete(device)}
                                        >
                                            <DeleteIcon />
                                        </IconButton>
                                    )}
                                </TableCell>
                            </TableRow>
                        ))}
                        {devices.length === 0 && (
                            <TableRow>
                                <TableCell colSpan={5} align="center">
                                    No edge devices registered.
                                </TableCell>
                            </TableRow>
                        )}
                    </TableBody>
                </Table>
            </TableContainer>

            <Dialog open={Boolean(pendingDelete)} onClose={() => setPendingDelete(null)}>
                <DialogTitle>Remove Device</DialogTitle>
                <DialogContent>
                    <DialogContentText>
                        Remove device <strong>{pendingDelete?.location_id}</strong>? Its API key will immediately stop authenticating.
                    </DialogContentText>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setPendingDelete(null)}>Cancel</Button>
                    <Button
                        color="error"
                        variant="contained"
                        disabled={deleteMutation.isPending}
                        onClick={() => pendingDelete && deleteMutation.mutate(pendingDelete.id)}
                    >
                        Delete
                    </Button>
                </DialogActions>
            </Dialog>
        </Box>
    );
};

export default DevicesPage;
