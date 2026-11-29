import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { getHotlists, createHotlist, deleteHotlist } from '../services/api';
import { Alert, Box, Typography } from '@mui/material';
import WarningIcon from '@mui/icons-material/Warning';
import { HotlistForm } from './Hotlist/HotlistForm';
import { HotlistTable } from './Hotlist/HotlistTable';
import { useToast } from '../contexts/ToastContextDefinition';
import { useAuth } from '../contexts/AuthContextDefinition';

export const HotlistManager = () => {
    const queryClient = useQueryClient();
    const { showToast } = useToast();
    const { user } = useAuth();
    const canEditHotlists = user?.role === 'admin' || user?.role === 'operator';
    const [plateNumber, setPlateNumber] = useState('');
    const [description, setDescription] = useState('');
    const [category, setCategory] = useState('danger');

    const { data: hotlists } = useQuery({
        queryKey: ['hotlists'],
        queryFn: getHotlists,
    });

    const createMutation = useMutation({
        mutationFn: createHotlist,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['hotlists'] });
            setPlateNumber('');
            setDescription('');
            showToast('Plate added to hotlist', 'success');
        },
        // Error handled globally by interceptor, but we can keep specific handling if needed.
        // For now, let's rely on global handler for generic errors.
    });

    const deleteMutation = useMutation({
        mutationFn: deleteHotlist,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['hotlists'] });
            showToast('Plate removed from hotlist', 'success');
        },
    });

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        if (plateNumber) {
            createMutation.mutate({ plate_number: plateNumber, description, category });
        }
    };

    return (
        <Box sx={{ width: '100%' }}>
            <Typography variant="h5" gutterBottom sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                <WarningIcon color="error" /> Hotlist Manager
            </Typography>

            {canEditHotlists ? (
                <HotlistForm
                    plateNumber={plateNumber}
                    setPlateNumber={setPlateNumber}
                    description={description}
                    setDescription={setDescription}
                    category={category}
                    setCategory={setCategory}
                    onSubmit={handleSubmit}
                    isSubmitting={createMutation.isPending}
                />
            ) : (
                <Alert severity="info" sx={{ mb: 2 }}>
                    Read-only view: <strong>operator</strong> or <strong>admin</strong> role is required to modify hotlists.
                </Alert>
            )}

            <HotlistTable
                hotlists={hotlists || []}
                onDelete={(id) => deleteMutation.mutate(id)}
                canDelete={canEditHotlists}
            />
        </Box>
    );
};
