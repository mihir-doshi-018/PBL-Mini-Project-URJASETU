import React, { useState, useEffect } from 'react';
import SupplyOverview from '../components/SupplyOverview';
import OptimizerComparison from '../components/OptimizerComparison';
import RecommendationPanel from '../components/RecommendationPanel';
import FeederTable from '../components/FeederTable';
import FairnessChart from '../components/FairnessChart';
import OverrideModal from '../components/OverrideModal';
import { api } from '../services/api';
import { AlertTriangle, CheckCircle } from 'lucide-react';

export default function Dashboard() {
  const [supplyData, setSupplyData] = useState(null);
  const [talukas, setTalukas] = useState([]);
  const [selectedTaluka, setSelectedTaluka] = useState('Atpadi');
  const [feeders, setFeeders] = useState([]);
  const [villages, setVillages] = useState([]);
  const [currentResult, setCurrentResult] = useState(null);
  const [comparisonData, setComparisonData] = useState(null);
  const [isOptimizing, setIsOptimizing] = useState(false);
  const [overrideFeeder, setOverrideFeeder] = useState(null);
  const [overrideCurrentMw, setOverrideCurrentMw] = useState(0);
  const [feedbackMessage, setFeedbackMessage] = useState(null);

  const loadScope = async (talukaValue) => {
    try {
      const [sData, fData, vData, tData] = await Promise.all([
        api.getSupplySummary(talukaValue),
        api.getFeeders(talukaValue),
        api.getVillages(talukaValue),
        api.getTalukas(),
      ]);
      setTalukas(tData);
      const effectiveTaluka = tData.some((t) => t.taluka === talukaValue) || talukaValue === 'ALL'
        ? talukaValue
        : (tData[0]?.taluka || 'ALL');
      if (effectiveTaluka !== talukaValue) {
        setSelectedTaluka(effectiveTaluka);
        return loadScope(effectiveTaluka);
      }
      setSupplyData(sData);
      setFeeders(fData);
      setVillages(vData);

      const comp = await api.compareOptimization({
        available_supply_mw: sData.available_supply_mw,
        criticality_weight: 0.50,
        fairness_weight: 0.30,
        essential_demand_weight: 0.20,
        strict_critical_protection: true,
        taluka: effectiveTaluka === 'ALL' ? null : effectiveTaluka,
      });
      setComparisonData(comp);
      setCurrentResult(comp.optimized);
    } catch (err) {
      console.error('Failed to load initial data:', err);
    }
  };

  useEffect(() => {
    loadScope('Atpadi');
  }, []);

  const handleTalukaChange = async (newTaluka) => {
    setSelectedTaluka(newTaluka);
    setIsOptimizing(true);
    await loadScope(newTaluka);
    setIsOptimizing(false);
  };

  const handleScenarioChange = async (scenarioType) => {
    try {
      setIsOptimizing(true);
      await api.setScenario(scenarioType);
      const sData = await api.getSupplySummary();
      setSupplyData(sData);

      const comp = await api.compareOptimization({
        available_supply_mw: sData.available_supply_mw,
        criticality_weight: 0.50,
        fairness_weight: 0.30,
        essential_demand_weight: 0.20,
        strict_critical_protection: true,
        taluka: selectedTaluka === 'ALL' ? null : selectedTaluka,
      });
      setComparisonData(comp);
      setCurrentResult(comp.optimized);
      showFeedback(`Scenario applied: ${scenarioType} (${sData.available_supply_mw} MW)`);
    } catch (err) {
      showFeedback(`Error applying scenario: ${err.message}`, 'error');
    } finally {
      setIsOptimizing(false);
    }
  };

  const handleSupplyChange = async (newSupplyMw) => {
    if (!supplyData) return;
    setSupplyData((prev) => ({
      ...prev,
      available_supply_mw: newSupplyMw,
      shortage_mw: Math.max(0, (prev.total_demand_mw || 25.2) - newSupplyMw),
    }));

    try {
      const comp = await api.compareOptimization({
        available_supply_mw: newSupplyMw,
        criticality_weight: 0.50,
        fairness_weight: 0.30,
        essential_demand_weight: 0.20,
        strict_critical_protection: true,
        taluka: selectedTaluka === 'ALL' ? null : selectedTaluka,
      });
      setComparisonData(comp);
      setCurrentResult(comp.optimized);
    } catch (err) {
      console.error('What-if update failed:', err);
    }
  };

  const handleRunOptimization = async (params) => {
    try {
      setIsOptimizing(true);
      const scopedParams = { ...params, taluka: selectedTaluka === 'ALL' ? null : selectedTaluka };
      const result = await api.runOptimization(scopedParams);
      setCurrentResult(result);
      const [updatedFeeders, updatedVillages] = await Promise.all([
        api.getFeeders(selectedTaluka),
        api.getVillages(selectedTaluka),
      ]);
      setFeeders(updatedFeeders);
      setVillages(updatedVillages);
      showFeedback(`Schedule ${result.result_id} generated and logged (${result.critical_protected_count} critical protected).`);
    } catch (err) {
      showFeedback(`Optimization failed: ${err.message}`, 'error');
    } finally {
      setIsOptimizing(false);
    }
  };

  const handleRunComparison = async (params) => {
    try {
      setIsOptimizing(true);
      const scopedParams = { ...params, taluka: selectedTaluka === 'ALL' ? null : selectedTaluka };
      const comp = await api.compareOptimization(scopedParams);
      setComparisonData(comp);
      setCurrentResult(comp.optimized);
      showFeedback('Baseline comparison updated.');
    } catch (err) {
      showFeedback(`Comparison failed: ${err.message}`, 'error');
    } finally {
      setIsOptimizing(false);
    }
  };

  const handleApproveSchedule = async (resultId, data) => {
    try {
      await api.approveAllocation(resultId, data);
      setCurrentResult((prev) => ({ ...prev, approval_status: 'APPROVED' }));
      showFeedback(`Schedule ${resultId} approved by ${data.operator_name}.`);
    } catch (err) {
      showFeedback(`Approval failed: ${err.message}`, 'error');
    }
  };

  const handleOpenOverride = (feeder, currentAllocated) => {
    setOverrideFeeder(feeder);
    setOverrideCurrentMw(currentAllocated);
  };

  const handleCommitOverride = async (overrideData) => {
    if (!currentResult?.result_id) return;
    try {
      const resp = await api.overrideAllocation(currentResult.result_id, overrideData);
      if (resp?.result) {
        setCurrentResult(resp.result);
      } else {
        setCurrentResult((prev) => {
          if (!prev) return prev;
          const newAllocations = (prev.allocations || []).map((a) =>
            a.feeder_id === overrideData.feeder_id
              ? {
                  ...a,
                  allocated_mw: overrideData.override_mw,
                  decision_reason: `Operator Override (${overrideData.operator_name}): ${overrideData.reason}`,
                }
              : a
          );
          return { ...prev, allocations: newAllocations, approval_status: 'OVERRIDDEN' };
        });
      }
      setOverrideFeeder(null);
      showFeedback(`Override saved: ${overrideData.feeder_id} set to ${overrideData.override_mw} MW.`);
    } catch (err) {
      showFeedback(`Override failed: ${err.message}`, 'error');
    }
  };

  const showFeedback = (msg, type = 'success') => {
    setFeedbackMessage({ text: msg, type });
    setTimeout(() => setFeedbackMessage(null), 4500);
  };

  return (
    <div>
      {feedbackMessage && (
        <div style={{
          position: 'fixed',
          bottom: '20px',
          right: '20px',
          zIndex: 1000,
          background: feedbackMessage.type === 'error' ? '#991B1B' : '#065F46',
          border: `1px solid ${feedbackMessage.type === 'error' ? 'var(--rose)' : 'var(--emerald)'}`,
          color: '#FFFFFF',
          padding: '0.65rem 1rem',
          borderRadius: 'var(--radius-md)',
          boxShadow: 'var(--shadow-modal)',
          display: 'flex',
          alignItems: 'center',
          gap: '0.55rem',
          fontSize: '0.82rem',
          fontWeight: 500,
        }}>
          {feedbackMessage.type === 'error' ? <AlertTriangle size={16} /> : <CheckCircle size={16} />}
          {feedbackMessage.text}
        </div>
      )}

      <SupplyOverview
        supplyData={supplyData}
        talukas={talukas}
        selectedTaluka={selectedTaluka}
        onTalukaChange={handleTalukaChange}
        feederCount={feeders.length}
        villageCount={villages.length}
        onScenarioChange={handleScenarioChange}
        onSupplyChange={handleSupplyChange}
        isRunning={isOptimizing}
      />

      <OptimizerComparison
        comparisonData={comparisonData}
        onApplyRecommended={(opt) => setCurrentResult(opt)}
      />

      <RecommendationPanel
        onRunOptimization={handleRunOptimization}
        onRunComparison={handleRunComparison}
        onApproveSchedule={handleApproveSchedule}
        currentResult={currentResult}
        isOptimizing={isOptimizing}
        availableSupply={supplyData?.available_supply_mw ?? 15.0}
      />

      <FeederTable
        feeders={feeders}
        allocations={currentResult?.allocations}
        onOverrideClick={handleOpenOverride}
      />

      <div style={{ marginTop: '1.15rem' }}>
        <FairnessChart
          villages={villages}
          feeders={feeders}
          villageBreakdown={currentResult?.village_breakdown}
        />
      </div>

      {overrideFeeder && (
        <OverrideModal
          feeder={overrideFeeder}
          currentAllocated={overrideCurrentMw}
          onClose={() => setOverrideFeeder(null)}
          onConfirm={handleCommitOverride}
        />
      )}
    </div>
  );
}
