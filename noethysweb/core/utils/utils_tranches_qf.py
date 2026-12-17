# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Recherche de la tranche de quotient familial d'un barème """

import decimal


def Get_qf_tranche(qf=None, tranches=[]):
    """
    Renvoie la valeur à comparer aux bornes des tranches [(qf_min, qf_max), ...] (bornes incluses).
    Un QF à décimales situé entre deux tranches appartient à la tranche inférieure :
    avec les tranches 0-400 et 401-650, un QF de 400.50 est assimilé à 400.
    Dans tous les autres cas, le QF est renvoyé sans modification.
    Attention, cette valeur ne sert qu'à choisir la tranche : un taux d'effort s'applique toujours au QF réel.
    """
    if qf is None:
        return None
    valeur = decimal.Decimal(str(qf))
    tranches = [(decimal.Decimal(str(qf_min)), decimal.Decimal(str(qf_max))) for qf_min, qf_max in tranches if qf_min is not None and qf_max is not None]
    if any(qf_min <= valeur <= qf_max for qf_min, qf_max in tranches):
        return qf
    maximums = [qf_max for qf_min, qf_max in tranches if qf_min <= qf_max < valeur < qf_max + 1]
    return max(maximums) if maximums else qf
