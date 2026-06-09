export const KNOWLEDGE_POINTS = [
  { id: 'arithmetic', name: '四则运算', category: '基础' },
  { id: 'fractions', name: '分数运算', category: '基础' },
  { id: 'negative_numbers', name: '负数', category: '基础' },
  { id: 'sets', name: '集合', category: '基础' },
  { id: 'logic', name: '逻辑推理', category: '基础' },
  { id: 'algebraic_expr', name: '代数式', category: '代数' },
  { id: 'factoring', name: '因式分解', category: '代数' },
  { id: 'sequence', name: '数列', category: '代数' },
  { id: 'linear_eq_1', name: '一元一次方程', category: '方程' },
  { id: 'linear_eq_2', name: '二元一次方程组', category: '方程' },
  { id: 'quadratic_eq', name: '一元二次方程', category: '方程' },
  { id: 'inequality', name: '不等式', category: '方程' },
  { id: 'coordinate', name: '坐标系', category: '函数' },
  { id: 'linear_func', name: '一次函数', category: '函数' },
  { id: 'quadratic_func', name: '二次函数', category: '函数' },
  { id: 'pythagorean', name: '勾股定理', category: '几何' },
  { id: 'similar_triangle', name: '相似三角形', category: '几何' },
  { id: 'trig_basic', name: '三角函数基础', category: '三角' },
  { id: 'probability', name: '概率初步', category: '统计' },
  { id: 'statistics', name: '统计学', category: '统计' },
]

export const CATEGORIES = [...new Set(KNOWLEDGE_POINTS.map((kp) => kp.category))]

export function labelForKnowledge(knowledgeId: string) {
  return KNOWLEDGE_POINTS.find((item) => item.id === knowledgeId)?.name || knowledgeId
}
