import React, { useEffect, useState } from 'react';
import axios from 'axios';

interface MLPrediction {
  available: boolean;
  signal: 'BUY' | 'SELL' | 'HOLD' | 'UNKNOWN' | 'ERROR';
  confidence: number;
  model_votes?: {
    buy_votes: number;
    sell_votes: number;
    hold_votes: number;
    total_models: number;
  };
  recommendation?: string;
  interpretation?: string;
  error?: string;
}

interface AIPrediction {
  available: boolean;
  analysis?: string;
  error?: string;
}

interface CombinedPredictions {
  stock_id: string;
  ml_prediction: MLPrediction;
  ai_prediction: AIPrediction;
  timestamp: string;
}

interface PricePredictionsProps {
  stockId: string;
}

const PricePredictions: React.FC<PricePredictionsProps> = ({ stockId }) => {
  const [predictions, setPredictions] = useState<CombinedPredictions | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchPredictions();
  }, [stockId]);

  const fetchPredictions = async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await axios.get(
        `http://localhost:5000/api/taiwan-stocks/price-prediction/combined/${stockId}`
      );

      setPredictions(response.data);
    } catch (err: any) {
      setError(err.response?.data?.error || 'Failed to fetch predictions');
      console.error('Error fetching predictions:', err);
    } finally {
      setLoading(false);
    }
  };

  const getSignalColor = (signal: string) => {
    switch (signal) {
      case 'BUY':
        return 'bg-red-100 text-red-800 border-red-300';
      case 'SELL':
        return 'bg-green-100 text-green-800 border-green-300';
      case 'HOLD':
        return 'bg-yellow-100 text-yellow-800 border-yellow-300';
      default:
        return 'bg-gray-100 text-gray-800 border-gray-300';
    }
  };

  const getSignalIcon = (signal: string) => {
    switch (signal) {
      case 'BUY':
        return '📈';
      case 'SELL':
        return '📉';
      case 'HOLD':
        return '⏸️';
      default:
        return '❓';
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
        <span className="ml-3 text-gray-600">載入價格預測中...</span>
      </div>
    );
  }

  if (error || !predictions) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4">
        <p className="text-red-800">❌ {error || '無法載入預測資料'}</p>
      </div>
    );
  }

  const { ml_prediction, ai_prediction } = predictions;

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-gray-900">
        價格預測分析
      </h2>

      {/* ML Prediction Section */}
      <div className="bg-white border-2 border-blue-200 rounded-lg shadow-md overflow-hidden">
        <div className="bg-gradient-to-r from-blue-500 to-blue-600 px-6 py-4">
          <h3 className="text-xl font-bold text-white flex items-center">
            🤖 機器學習預測 (Yu Cheng 6模型系統)
          </h3>
          <p className="text-blue-100 text-sm mt-1">
            純數據驅動 • 技術指標分析 • 無主觀判斷
          </p>
        </div>

        <div className="p-6">
          {ml_prediction.available ? (
            <>
              {/* Signal Badge */}
              <div className="flex items-center justify-between mb-4">
                <div
                  className={`inline-flex items-center px-6 py-3 rounded-full border-2 text-lg font-bold ${getSignalColor(
                    ml_prediction.signal
                  )}`}
                >
                  <span className="text-2xl mr-2">
                    {getSignalIcon(ml_prediction.signal)}
                  </span>
                  {ml_prediction.signal}
                </div>

                <div className="text-right">
                  <div className="text-sm text-gray-600">信心度</div>
                  <div className="text-3xl font-bold text-blue-600">
                    {(ml_prediction.confidence * 100).toFixed(0)}%
                  </div>
                </div>
              </div>

              {/* Model Votes */}
              {ml_prediction.model_votes && (
                <div className="bg-gray-50 rounded-lg p-4 mb-4">
                  <h4 className="font-semibold text-gray-700 mb-3">
                    模型投票分佈 ({ml_prediction.model_votes.total_models} 個模型)
                  </h4>
                  <div className="space-y-2">
                    <div className="flex items-center">
                      <span className="w-20 text-sm text-gray-600">買入:</span>
                      <div className="flex-1 bg-gray-200 rounded-full h-6 overflow-hidden">
                        <div
                          className="bg-red-500 h-full flex items-center justify-end pr-2"
                          style={{
                            width: `${
                              (ml_prediction.model_votes.buy_votes /
                                ml_prediction.model_votes.total_models) *
                              100
                            }%`,
                          }}
                        >
                          <span className="text-white text-sm font-semibold">
                            {ml_prediction.model_votes.buy_votes}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center">
                      <span className="w-20 text-sm text-gray-600">持有:</span>
                      <div className="flex-1 bg-gray-200 rounded-full h-6 overflow-hidden">
                        <div
                          className="bg-yellow-500 h-full flex items-center justify-end pr-2"
                          style={{
                            width: `${
                              (ml_prediction.model_votes.hold_votes /
                                ml_prediction.model_votes.total_models) *
                              100
                            }%`,
                          }}
                        >
                          <span className="text-white text-sm font-semibold">
                            {ml_prediction.model_votes.hold_votes}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center">
                      <span className="w-20 text-sm text-gray-600">賣出:</span>
                      <div className="flex-1 bg-gray-200 rounded-full h-6 overflow-hidden">
                        <div
                          className="bg-green-500 h-full flex items-center justify-end pr-2"
                          style={{
                            width: `${
                              (ml_prediction.model_votes.sell_votes /
                                ml_prediction.model_votes.total_models) *
                              100
                            }%`,
                          }}
                        >
                          <span className="text-white text-sm font-semibold">
                            {ml_prediction.model_votes.sell_votes}
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* Recommendation */}
              {ml_prediction.recommendation && (
                <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mb-3">
                  <p className="text-blue-900 font-medium">
                    {ml_prediction.recommendation}
                  </p>
                </div>
              )}

              {/* Interpretation */}
              {ml_prediction.interpretation && (
                <p className="text-gray-700 text-sm">
                  💡 {ml_prediction.interpretation}
                </p>
              )}

              {/* Models Used */}
              <div className="mt-4 pt-4 border-t border-gray-200">
                <p className="text-xs text-gray-500">
                  使用模型: MACD MomentumSet • MACD StructureSet • RSI • KD • BBAND • BIAS
                </p>
              </div>
            </>
          ) : (
            <div className="text-center py-8">
              <p className="text-gray-600">
                ⚠️ {ml_prediction.error || '此股票暫無ML預測資料'}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* AI Prediction Section */}
      <div className="bg-white border-2 border-purple-200 rounded-lg shadow-md overflow-hidden">
        <div className="bg-gradient-to-r from-purple-500 to-purple-600 px-6 py-4">
          <h3 className="text-xl font-bold text-white flex items-center">
            🧠 AI 智能預測 (RAG + Gemini)
          </h3>
          <p className="text-purple-100 text-sm mt-1">
            整合多源數據 • 新聞情緒 • 基本面分析 • AI推理
          </p>
        </div>

        <div className="p-6">
          {ai_prediction.available ? (
            <>
              <div className="prose max-w-none">
                <div className="whitespace-pre-wrap text-gray-800 leading-relaxed">
                  {ai_prediction.analysis}
                </div>
              </div>

              <div className="mt-6 p-4 bg-yellow-50 border-l-4 border-yellow-400 rounded">
                <p className="text-sm text-yellow-800">
                  ⚠️ <strong>教育用途聲明:</strong> 此預測僅供教育參考，不構成投資建議。
                  投資有風險，請謹慎評估並諮詢專業顧問。
                </p>
              </div>

              <div className="mt-4 pt-4 border-t border-gray-200">
                <p className="text-xs text-gray-500">
                  數據來源: ML模型預測 • 技術指標 • 新聞情緒 • 基本面數據
                </p>
              </div>
            </>
          ) : (
            <div className="text-center py-8">
              <p className="text-gray-600">
                ⚠️ {ai_prediction.error || 'AI預測服務暫時無法使用'}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Comparison Summary */}
      <div className="bg-gradient-to-r from-gray-50 to-gray-100 border border-gray-300 rounded-lg p-6">
        <h4 className="font-bold text-gray-800 mb-3 flex items-center">
          ⚖️ 預測對比總結
        </h4>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-white rounded p-4 border border-blue-200">
            <h5 className="font-semibold text-blue-700 mb-2">
              ML預測 (技術面)
            </h5>
            <p className="text-sm text-gray-700">
              {ml_prediction.available
                ? `信號: ${ml_prediction.signal} (${(
                    ml_prediction.confidence * 100
                  ).toFixed(0)}% 確信度)`
                : '無資料'}
            </p>
          </div>
          <div className="bg-white rounded p-4 border border-purple-200">
            <h5 className="font-semibold text-purple-700 mb-2">
              AI預測 (綜合面)
            </h5>
            <p className="text-sm text-gray-700">
              {ai_prediction.available
                ? '結合技術、基本面、新聞等多維度分析'
                : '服務暫時無法使用'}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PricePredictions;
